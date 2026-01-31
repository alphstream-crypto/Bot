import os
import json
from datetime import datetime
from playwright.sync_api import sync_playwright

# === الإعدادات الثابتة للموقع ===
WEBSITE_URL = "https://agents.ichancy.com"
SESSIONS_DIR = "ichancy_sessions"

# Selectors مبنية على HTML الفعلي للموقع
SELECTORS = {
    "username_input": "input[name='username']",
    "password_input": "input[name='password']",
    "login_button": "button[type='submit']",
    "post_login_indicator": ".dashboard, #sidebar, .navbar-brand"  # عناصر موجودة بعد الدخول
}

# ================================

def ensure_sessions_dir():
    if not os.path.exists(SESSIONS_DIR):
        os.makedirs(SESSIONS_DIR)

def get_session_path(username):
    safe_name = "".join(c for c in username if c.isalnum() or c in ('_', '-'))
    return os.path.join(SESSIONS_DIR, f"{safe_name}.json")

def alert_user(message):
    """تنبيه واضح عند ظهور حماية"""
    print("\n" + "="*60)
    print(f"🚨 {message}")
    print("="*60)

def handle_protection(page, context, username):
    """
    يتحقق من وجود أي شكل من أشكال الحماية (Cloudflare, CAPTCHA, إلخ)
    وينتظر تدخل المستخدم إذا لزم الأمر.
    """
    page.wait_for_timeout(1500)  # انتظر التحميل
    
    # جلب المحتوى والعنوان
    try:
        content = page.content().lower()
        title = page.title().lower()
    except:
        content = ""
        title = ""

    # مؤشرات الحماية الشائعة
    protection_indicators = [
        "captcha", "verify you are human", "security check",
        "cloudflare", "access denied", "checking your browser",
        "just a moment", "enable javascript"
    ]
    
    has_text_protection = any(kw in content or kw in title for kw in protection_indicators)
    has_recaptcha = page.is_visible(".g-recaptcha")
    has_cf_challenge = page.is_visible("#challenge-form") or "cloudflare" in title

    if has_text_protection or has_recaptcha or has_cf_challenge:
        alert_user("تم اكتشاف حماية (مثل CAPTCHA أو Cloudflare)! الرجاء الحل يدويًا.")
        print("⏳ انتظر حتى تحل التحدي في نافذة المتصفح...")
        print("→ بعد الانتهاء، اضغط ENTER هنا للاستمرار.")
        input()  # توقف حتى يتدخل المستخدم
        
        # بعد الحل، حاول التأكد من أننا في الصفحة الصحيحة
        try:
            page.wait_for_selector(SELECTORS["post_login_indicator"], timeout=5000)
        except:
            # إذا لم نكن داخلًا، عد إلى الصفحة الرئيسية
            page.goto(WEBSITE_URL)
        
        # احفظ الجلسة الجديدة (قد تكون قد تغيرت بعد CAPTCHA)
        context.storage_state(path=get_session_path(username))
        print("✅ تم تحديث الجلسة بعد حل الحماية.")

def login_new_account(browser):
    """إضافة حساب جديد يدويًا"""
    print("\n➕ إضافة حساب جديد إلى agents.ichancy.com")
    username = input("  أدخل اسم المستخدم أو البريد: ").strip()
    password = input("  أدخل كلمة المرور: ").strip()
    
    if not username or not password:
        print("❌ يجب إدخال اسم المستخدم وكلمة المرور.")
        return None

    session_path = get_session_path(username)
    if os.path.exists(session_path):
        print(f"ℹ️  الحساب '{username}' موجود مسبقًا. سيتم استخدام جلسته.")
        return username

    print(f"\n🔐 جاري محاولة الدخول لـ '{username}'...")
    page = browser.new_page()
    context = page.context

    try:
        # فتح الموقع (قد تظهر حماية هنا!)
        page.goto(WEBSITE_URL, timeout=15000)
        handle_protection(page, context, username)

        # التأكد من وجود حقول الدخول
        page.wait_for_selector(SELECTORS["username_input"], timeout=10000)

        # إدخال البيانات
        page.fill(SELECTORS["username_input"], username)
        page.fill(SELECTORS["password_input"], password)
        page.click(SELECTORS["login_button"])

        # قد تظهر حماية ثانية بعد الضغط!
        handle_protection(page, context, username)

        # انتظر تحميل لوحة التحكم
        page.wait_for_selector(SELECTORS["post_login_indicator"], timeout=15000)
        print("✅ تم الدخول بنجاح!")

        # حفظ الجلسة
        context.storage_state(path=session_path)
        print(f"💾 تم حفظ الجلسة لـ '{username}'")

        page.close()
        return username

    except Exception as e:
        print(f"❌ فشل الدخول: {str(e)}")
        page.close()
        return None

def main():
    ensure_sessions_dir()
    accounts = []

    with sync_playwright() as p:
        # تشغيل المتصفح مرئيًا (ضروري لحل CAPTCHA)
        browser = p.chromium.launch(
            headless=False,
            slow_mo=150,  # جعل الحركات بشرية
            args=["--disable-blink-features=AutomationControlled"]
        )

        while True:
            print("\n" + "="*50)
            print("🛡️  مدير حسابات agents.ichancy.com")
            print("="*50)
            print("1. إضافة حساب جديد")
            print("2. عرض الحسابات المحفوظة")
            print("3. الخروج")
            choice = input("\nاختر خيارًا (1-3): ").strip()

            if choice == "1":
                user = login_new_account(browser)
                if user and user not in accounts:
                    accounts.append(user)
            elif choice == "2":
                saved_files = [f for f in os.listdir(SESSIONS_DIR) if f.endswith(".json")]
                if saved_files:
                    print("\n📁 الحسابات المحفوظة:")
                    for f in saved_files:
                        print(f"  - {f.replace('.json', '')}")
                else:
                    print("\n📭 لا توجد حسابات محفوظة بعد.")
            elif choice == "3":
                print("👋 شكرًا لاستخدامك النظام!")
                break
            else:
                print("❌ خيار غير صحيح.")

        browser.close()

if __name__ == "__main__":
    main()