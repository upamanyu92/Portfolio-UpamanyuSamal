"""All Naukri DOM knowledge lives here. UNVERIFIED: written from memory of the site, and Naukri
changes class names often. Run `naukri-agent probe` on your machine to see which ones match, then
fix this file. Several are lists: the first selector that matches wins."""

# Search results page
CARD = ".srp-jobtuple-wrapper, article.jobTuple"
CARD_TITLE = "a.title"
CARD_COMPANY = "a.comp-name, .comp-name"
CARD_LOCATION = ".locWraper, .loc, .location"
CARD_SALARY = ".sal-wrap, .sal"
CARD_EXPERIENCE = ".exp-wrap, .exp"

# Job detail page
DESCRIPTION = [
    "[class*='dang-inner-html']",
    "section[class*='job-desc']",
    "[class*='JDC__dang']",
    ".job-desc",
]

# Apply flow
APPLY_BTN = "#apply-button, button.apply-button"
EXTERNAL_BTN = "#company-site-button, button:has-text('Apply on company site')"
ALREADY_APPLIED = "#already-applied, button:has-text('Applied')"
CHATBOT = "[class*='chatbot'], [class*='chatBot'], .chatbot_Drawer"
SUCCESS_TEXT = r"successfully applied|you have applied|application sent"

# Auth
AUTH_COOKIE = "nauk_at"  # session JWT cookie set after login (unverified: confirm with `probe`)
LOGIN_URL = "https://www.naukri.com/nlogin/login"
HOME_URL = "https://www.naukri.com/"
