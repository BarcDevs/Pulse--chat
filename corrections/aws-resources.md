# Corrections — Aws Resources

⚠️ Load only when following a link from [[corrections/index]] for a specific entry, or scanning for a lesson in this topic — not routinely.

---

## 24/11/2026 — Do not put non-secret config in AWS Secrets Manager

**Correct fact:** Non-sensitive settings, such as the server copy, path and prefix values in the chat AWS setup, must not be stored in AWS Secrets Manager. Secrets Manager costs about $0.40 per secret per month, and the user rejected this design. Keep such values in plain config or the setup script instead.

**Lesson:** Secrets Manager adds a per-secret monthly cost, and the values are not secrets.

**Source:** user, auto-recorded: "לא, ממש לא. למה אתה מנסה לבנות סיקרט? קודם כל זה סיקרט, שהוא יבזבז לי 40 סנט לחודש, וגם למה את כל הנתיב ולמה בסיקרט? למה הגרסה של השרת נמצאת בסיקרט? אתה רוצה שהוא יהיה בסיקרט.????"

## 24/11/2026 — Chat API version is set in the Docker build, not Parameter Store

**Correct fact:** The chat's API version (CHAT_API_VERSION) must be set in the Docker build script, the same way the Node server's version is set, not stored as a Parameter Store value. This refines the existing entry 'Do not put non-secret config in AWS Secrets Manager' by also ruling out Parameter Store for this value.

**Lesson:** The user said the API version is supposed to be set in the build, like the server's version in Node, and that it does not belong in Secrets Manager.

**Source:** user, auto-recorded: "reply 1 > Next step: you still need to run the setup script. The command now takes the version, which you choose and I won’t write: לא נכון, כי אני אמרתי לך שזה לא יושב בסיקרט מנג'ר, ה-API version, זה"
