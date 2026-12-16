# Sub-processor register

| Provider | Role | Location | Data |
|---|---|---|---|
| Render | Hosting of API and static site | Frankfurt (API); static site CDN | requests, IP in logs |
| Neon | PostgreSQL | Frankfurt | accounts, saved history |
| Cloudflare | DNS, domain registrar | Global | DNS queries |
| Scaleway | Transactional email (sign-in links) | EU | recipient email, link |
| Google | Sign-in (optional) | Global | email, account id |
| OpenAI / Google Gemini | AI assessment | Possibly outside EU/EEA | self-report text, not stored by us |
| Umami Cloud | Aggregate analytics (if enabled) | EU | page views, no personal data |

Update this file and the Privacy page together when a provider changes.
