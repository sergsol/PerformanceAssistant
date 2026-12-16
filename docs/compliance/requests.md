# Handling access and erasure requests

Requests arrive at privacy@performcompass.com. Reply within 30 days.

1. Check the request comes from the account's email address. If it does not, ask the sender to write from it.
2. Run on the server with `DATABASE_URL` set (Render shell):
   - Access: `python -m app.admin dump person@example.com` and send the JSON to that address.
   - Erasure: `python -m app.admin erase person@example.com`. This deletes the account, identities, sessions, saved results and sign-in links. Backups expire within 4 weeks.
3. Confirm by email what was done. Keep only a note with the date and request type, without personal data.
