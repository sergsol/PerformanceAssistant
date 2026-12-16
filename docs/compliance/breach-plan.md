# Personal data breach plan

1. Contain: rotate `SECRET_KEY` (signs sessions), the database password and the mail API key in Render/Neon/Scaleway; revoke sessions if needed by truncating `refresh_tokens`.
2. Assess: what data (emails, saved results), how many people, since when. Check Render and Neon logs.
3. Notify the supervisory authority within 72 hours if there is a risk to people (Art. 33). Notify affected users without undue delay if the risk is high (Art. 34), by email from privacy@performcompass.com.
4. Record the incident, cause and fix in this folder.
