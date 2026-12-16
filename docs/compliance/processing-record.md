# Record of processing

| Activity | Data | Purpose | Legal basis | Stored? |
|---|---|---|---|---|
| Assessment (anonymous or signed in) | role, level, optional company/context, self-report text | Produce the assessment | Contract, Art. 6(1)(b) | No. Sent once to the AI provider, never written by the server |
| Abuse limiting | IP address | Rate limits | Legitimate interest, Art. 6(1)(f) | Memory only, up to 1 hour |
| Account | email, sign-in method, plan, created/last-login dates, hashed session tokens | Sign-in | Contract, Art. 6(1)(b) | Postgres (Neon, Frankfurt) |
| Sign-in link | email, hashed token, expiry | Email sign-in | Contract, Art. 6(1)(b) | Postgres, valid 15 minutes |
| Saved history (paid) | result without evidence quotes, role, date, label | Progress tracking | Contract, Art. 6(1)(b) | Postgres |
| Company profile (paid) | size band, type, team structure, evaluation style, description (user-written) | Tailor assessments to the company | Contract, Art. 6(1)(b) | Postgres; sent to the AI provider with each assessment |
| Visit statistics | aggregate page views, no cookies | Product insight | Legitimate interest | Umami Cloud (EU) |

Controller: Testing Serhii Soloshchenko, NIP 5223234453 (registered address: to be added). Contact: privacy@performcompass.com.
