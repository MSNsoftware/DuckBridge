# 📋 تاریخچه تغییرات و نسخه‌ها (Changelog)

تمام تغییرات کلیدی، رفع ایرادات و بهبودهای اعمال‌شده در DuckBridge در این بخش ثبت می‌شود.

---

## [0.1.9] - 2026-11-30

<div dir="rtl">

### تغییرات نسبت به آخرین انتشار عمومی `0.1.7`

#### بهبودها
- نصب‌کننده‌های مستقل Windows x64 با فرمت EXE و MSI، همراه با Python، Node.js، `jsdom` و نصب‌کنندهٔ آفلاین WebView2؛ بدون نصب وابستگی هنگام اجرای برنامه.
- انتقال راه‌اندازی و ری‌استارت سرور به پس‌زمینه و نمایش وضعیت و خطاهای شروع؛ اعلام آمادگی فقط پس از پاسخ موفق بررسی سلامت.
- ادغام واکشی‌های هم‌زمان فهرست مدل‌ها و حفظ سلامت/متریک مستقل از واکشی کند کاتالوگ.

#### رفع ایرادها
- لغو استریم، حلقهٔ رویداد سرور را مسدود نمی‌کند؛ صف محدود و پاسخ بالادستی در پایان worker پاک می‌شوند و ظرفیت یک درخواست هم‌زمان تا پایان واقعی آن حفظ می‌شود.
- رعایت cooldown پس از انتظار در صف و اصلاح خروج FIFO تصویر تا نگهداری دقیق ۵۰ تصویر آخر.
- اصلاح اتصال محلی هنگام گوش دادن روی همهٔ آدرس‌ها یا فعال بودن پروکسی سیستم، و جلوگیری از بازنویسی وضعیت توسط درخواست قدیمی یا راه‌اندازی لغوشده.
- رفع شکست بیلد ویندوز با پایان‌خط CRLF؛ انتشار خودکار نسخهٔ جدید از شاخهٔ `main` با بررسی یادداشت‌های دوزبانه، امضای updater و فایل SHA-256.
- حذف importها، helper و تصویر بلااستفاده، و SDK پایتونی OpenAI و وابستگی‌های اختصاصی آن از بستهٔ سرور.

**ارتقا:** از منوی Tray خارج شوید و همان نوع نصب‌کنندهٔ قبلی (EXE یا MSI) را اجرا کنید؛ شناسهٔ نصب و تنظیمات حفظ می‌شوند و حذف دستی لازم نیست. تغییرات بسته‌بندی `0.1.8` نیز در این انتشار قرار دارند، چون آن نسخه Release عمومی نداشت.

**محدودیت شناخته‌شده:** در ویندوز، پس از لغو استریم با اتصال شبکهٔ متوقف‌شده، درخواست بعدی ممکن است تا پایان مهلت خواندن شبکه منتظر بماند؛ بررسی سلامت و رابط برنامه پاسخ‌گو می‌مانند.

[مشاهدهٔ همهٔ تغییرات](https://github.com/MSNsoftware/DuckBridge/compare/v0.1.7...v0.1.9)

</div>

<div dir="ltr">

### Changes since the last public release, `0.1.7`

#### Changed
- Ship self-contained Windows x64 EXE and MSI installers with Python, Node.js, `jsdom`, and offline WebView2; no dependency installation at application startup.
- Move server startup/restart off the UI thread, surface progress/errors, and report readiness only after a successful health check.
- Coalesce concurrent model-catalog refreshes and keep health/metrics polling independent of slow catalog responses.

#### Fixed
- Stream cancellation keeps the server event loop responsive; the worker closes its bounded-queue and upstream response resources while retaining the single-upstream-call limit until it exits.
- Recheck cooldown after queueing and keep the newest 50 cached images in FIFO order.
- Fix local connections with wildcard bind addresses or system proxies; prevent stale requests and cancelled startup attempts from overwriting current state.
- Fix Windows release checks with CRLF line endings; automatically publish new versions pushed to `main` with validated bilingual notes, updater signatures, and SHA-256 checksums.
- Remove unused imports, a helper and image asset, and the unused OpenAI Python SDK and its dedicated dependencies from the server bundle.

**Upgrade:** Quit from the tray and run the same installer type as before (EXE or MSI). Installation identity and settings are preserved; manual uninstallation is unnecessary. This release also includes the `0.1.8` packaging changes because that version had no public release.

**Known limitation:** On Windows, cancelling a stream with a stalled network connection may leave the next upstream request waiting until the network read timeout. Health checks and the application interface remain responsive.

[Full changelog](https://github.com/MSNsoftware/DuckBridge/compare/v0.1.7...v0.1.9)

</div>

---

## [0.1.8] - 2026-11-30

<div dir="rtl">

### نصب مستقل و راه‌اندازی پاسخ‌گو در ویندوز
- قرار گرفتن Python، همهٔ وابستگی‌های سرور، Node.js و `jsdom` داخل ست‌آپ؛ بدون نصب پکیج هنگام اجرای برنامه.
- همراه داشتن نصب‌کنندهٔ آفلاین WebView2 و ساخت بسته‌های Windows x64 با فرمت EXE و MSI.
- انتقال عملیات راه‌اندازی و ری‌استارت سرور به پس‌زمینه برای جلوگیری از هنگ رابط کاربری؛ آماده اعلام شدن سرور فقط پس از پاسخ موفق بررسی سلامت.
- نمایش وضعیت راه‌اندازی و خطاهای شروع خودکار، همراه با کنترل تلاش‌های هم‌زمان و لغوشدهٔ راه‌اندازی.
- اصلاح بررسی سلامت سرور هنگام گوش دادن روی همهٔ آدرس‌ها یا فعال بودن پروکسی سیستم؛ جلوگیری از تغییر پورت توسط راه‌اندازی لغوشده و اولویت دادن به توقف نسبت به ری‌استارت در انتظار.
- حفظ شناسهٔ نصب قبلی و تنظیمات برای ارتقا از نسخهٔ `0.1.7`؛ اجرای ست‌آپ جدید جایگزین حذف دستی است. پیش از ارتقا، از منوی Tray برنامه خارج شوید و همان نوع نصب‌کنندهٔ قبلی را اجرا کنید.

</div>

<div dir="ltr">

### Self-contained Windows installation and responsive startup
- Bundle embedded Python and all server packages, Node.js, and `jsdom`; remove package installation from application startup.
- Include the offline WebView2 installer and build Windows x64 EXE/NSIS and MSI installers.
- Move blocking startup/restart work off the UI thread and report the server ready only after its health check succeeds.
- Surface automatic-start errors and startup progress; handle concurrent and cancelled startup attempts.
- Fix local readiness with wildcard bind addresses and system proxies; prevent cancelled workers from changing the active port and let Stop cancel a pending restart.
- Preserve the existing installation identity and settings when upgrading from `0.1.7`. Quit from the tray and run the same installer type as before; manual uninstallation is unnecessary.

</div>

---

## [0.1.7] - 2026-11-20

<div dir="rtl">

### 🌐 یکپارچه‌سازی و رفع تداخل زبان‌های رابط کاربری (UI i18n & Localization)
- **اجرای ۱۰۰٪ بی‌صدا و مخفی پروسه‌ها در ویندوز (Headless Execution):** تعمیم فلگ `CREATE_NO_WINDOW` به تمامی پروسه‌های فرزند شامل پایش و نصب پکیج‌های پایتون (pip) و نصب ماژول‌های نود (npm)، به‌طوری که هنگام اجرای اولیه برنامه دیگر هیچ پنجره یا ترمینال سیاه رنگی ظاهر و ناپدید نمی‌شود.
- **جداسازی کامل دیکشنری‌های زبان:** برطرف شدن مشکل تداخل زبان انگلیسی و فارسی؛ هیچ متن هاردکدشده‌ی فارسی در محیط کاربری انگلیسی و هیچ متن انگلیسی غیرضروری در محیط فارسی نمایش داده نمی‌شود.
- **ترجمه داینامیک پیام‌های خطا (`localizeError`):** خطاهای بازگشتی سرور محلی (نظیر سقف مصرف ۴۲۹، خطای امنیتی ۴۱۸، مفقود بودن پکیج jsdom یا node) به‌صورت هوشمند متناسب با زبان فعال برنامه ترجمه می‌شوند.
- **رفع پیام اولیه محیط چت تست زنده:** پیام خوش‌آمدگویی و تست در حالت انگلیسی به‌طور خودکار انگلیسی و در حالت فارسی به‌طور کامل فارسی نمایش داده می‌شود.
- **استانداردسازی خطاهای FastAPI:** پیام‌های خطای سرور محلی برای کلاینت‌های استاندارد OpenAI (نظیر Cursor، Continue و Chatbox) به فرمت رسمی انگلیسی استاندارد بازگردانده می‌شوند.
- **بومی‌سازی تمامی دکمه‌ها و فرم‌ها:** دکمه‌های «توقف استریم»، «تنظیمات پروکسی»، «کپی آدرس»، «تولید تصویر» و اعلان‌های سیستم متناسب با زبان کاربر به‌روزرسانی شدند.

</div>

<div dir="ltr">

### 🌐 Complete UI i18n & Language Unification
- **100% Headless Process Execution on Windows:** Enforced `CREATE_NO_WINDOW` flag across all child processes (pip dependency checks/installs, node checks, npm install), completely eliminating any flashing console/terminal windows on application startup.
- **Zero Language Leakage:** Completely eliminated hardcoded Persian text appearing in English mode and untranslated English elements appearing in Persian mode.
- **Dynamic Error Localization:** Added `localizeError` helper to dynamically translate backend errors (429 Rate Limit, 418 Bot Challenge, missing dependencies) according to the active UI language.
- **Playground Chat Greeting:** The live chat test greeting now dynamically updates between Persian and English without requiring page reloads or persisting stale messages.
- **OpenAI Standard Backend Errors:** Standardized FastAPI JSON error responses in English so external AI development environments (Cursor, Windsurf, Continue) receive expected error payloads.
- **Form Controls & Modals:** Localized all UI buttons, tooltips, placeholders, and system notifications.

</div>

---

## [0.1.6] - 2026-11-20

<div dir="rtl">

### ⚡ پایداری، رفع باگ‌های ارتباطی و معماری Zero-DB
- **مهاجرت به معماری ۱۰۰٪ درون‌حافظه‌ای (Zero-DB):** حذف کامل دیتابیس SQLite و کدهای مسدودکننده دیسک؛ صفر ثانیه تاخیر و حذف کامل خطاهای قفل پایگاه داده (`database is locked`).
- **واچ‌داگ هوشمند استریم (Stream Watchdog):** اضافه شدن تایم‌اوت ۴۵ ثانیه‌ای برای بستن ارتباطات مرده و آزادسازی فوری سمافور پردازش همزمانی.
- **ارسال فریم پایانی استریم SSE (`finish_reason: "stop"`):** تطابق ۱۰۰٪ با پروتکل OpenAI با ارسال فریم پایانی استاندارد پیش از `data: [DONE]` جهت جلوگیری از معلق ماندن کلاینت‌ها.
- **مدیریت سوکت‌های `TIME_WAIT` ویندوز:** رفع پرش ناخواسته پورت هنگام راه‌اندازی مجدد سرور محلی با مکانیزم تلاش مجدد تا ۱.۲ ثانیه.
- **آدرس‌دهی کامل تصاویر تولیدشده (Absolute URLs):** بازگرداندن URL کامل با پروتکل و هاست معتبر در `/v1/images/generations` برای کلاینت‌هایی مانند Chatbox.
- **پشتیبانی کامل از پیام‌های ساختاریافته AI Agents:** پذیرش پیام‌های با `content: null` و محتوای آرایه‌ای در Cursor و Continue جهت رفع خطاهای ۴۲۲ Validation Error.
- **حل چالش در پس‌زمینه بدون پرش پنجره:** اضافه شدن فلگ `CREATE_NO_WINDOW` در ویندوز جهت جلوگیری از چشمک زدن خط فرمان Node.js.
- **پشتیبانی از پروکسی امن SOCKS5h:** ارتقای خودکار پروکسی به پروتکل `socks5h://` جهت حل ریموت DNS و عبور از اختلالات شبکه.
- **دکمه لغو و کنترل استریم در تست زنده:** اضافه شدن دکمه Stop در محیط تست زنده با استفاده از `AbortController`.

</div>

<div dir="ltr">

### ⚡ Stability, Protocol Compliance & Zero-DB Architecture
- **100% In-Memory Architecture (Zero-DB):** Completely removed SQLite database overhead and disk locking issues; instant startup and zero database locking.
- **Stream Idle Watchdog:** 45-second inactivity watchdog that automatically closes hung connections and releases the upstream concurrency semaphore.
- **Standard SSE Stop Chunks:** Emits OpenAI-compliant `finish_reason: "stop"` chunks before `data: [DONE]` to prevent client hanging.
- **Windows Socket TIME_WAIT Mitigation:** Prevents port-hopping during one-click server restarts by polling socket availability for up to 1.2s.
- **Absolute Image URLs:** `/v1/images/generations` now returns reachable absolute URLs (`http://127.0.0.1:8765/v1/images/content/{id}`) to eliminate `MissingSchema` errors.
- **Multimodal & Null Content Handling:** Relaxed schema validation to allow `content: null` and array payloads from agentic tools (Cursor/Continue).
- **Silent Node.js Execution:** Added `CREATE_NO_WINDOW` flag (0x08000000) on Windows to prevent console flashing during challenge evaluation.
- **SOCKS5h Remote DNS:** Seamlessly rewrites SOCKS proxies to `socks5h://` to resolve DNS remotely and bypass ISP blocks.
- **Playground Stream Abort:** Interactive stop button in the Live Chat runner powered by `AbortController`.

</div>

---

## [0.1.5] - 2026-11-19

<div dir="rtl">

- اضافه شدن پشتیبانی از سیستم Tray و مقیم شدن در تسک‌بار ویندوز
- استارت خودکار سرور و برنامه هنگام ورود به سیستم
- پشتیبانی از پوسته‌های تاریک و روشن
- بهبود اولیه مدیریت پروکسی

</div>

<div dir="ltr">

- Windows system tray minimization and background resident support.
- Auto-start at system boot.
- Light and dark theme switching.
- Initial proxy list management.

</div>
