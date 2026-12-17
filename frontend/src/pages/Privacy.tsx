import Nav from '../components/Nav'
import { ANALYTICS_ENABLED, ANALYTICS_PROVIDER } from '../analytics'
import { ACCOUNTS_ENABLED } from '../api/auth'

const CONTACT = 'https://github.com/sergsol/PerformanceAssistant/issues'
const PRIVACY_EMAIL = 'privacy@performcompass.com'
const CONTROLLER = 'Testing Serhii Soloshchenko (NIP 5223234453), ul. Ogniowa 4/52, Warszawa, Poland'

const SECTIONS: { title: string; body: string[] }[] = [
  {
    title: 'Short version',
    body: ACCOUNTS_ENABLED
      ? [
          'There are two ways to use Performance Assistant. Without an account, nothing you type is saved: it is used once to generate your assessment. If you sign in, we store your email address and basic account data. On the paid plan we also store the assessment results you choose to save, but never the text you wrote to get them.',
          ANALYTICS_ENABLED
            ? 'The site uses cookieless, aggregate visit statistics that never include what you type.'
            : 'The site uses no analytics.',
        ]
      : [
          ANALYTICS_ENABLED
            ? 'Performance Assistant has no accounts, no database of user content and no cookies. What you type is used once to generate your assessment and is not saved by this app. The site uses cookieless, aggregate visit statistics that never include what you type.'
            : 'Performance Assistant has no accounts, no database of user content, no cookies and no analytics. What you type is used once to generate your assessment and is not saved by this app.',
        ],
  },
  {
    title: 'What happens to what you type',
    body: [
      'Your role and level, the optional company and context fields, and your self-assessment text are sent from your browser to this app’s server over HTTPS. The server forwards them, together with the scorecard, to an AI model provider (OpenAI or Google Gemini, depending on how the service is configured) and returns the result to you.',
      'The server does not write your text or the result to any database or log. Error logs record only a status code or error type, never your content.',
      'Your role/level and the optional company and context fields are kept in your browser tab’s session storage so a reload works. They never leave your device except inside the request above, and disappear when you close the tab.',
    ],
  },
  {
    title: 'AI model providers',
    body: [
      'The AI provider receives your text in order to produce the assessment and handles it under its own terms and retention rules, which this app does not control. These providers may process data outside the EU/EEA. Please do not enter confidential company information, trade secrets, or personal data about other people (for example colleagues’ names or health details).',
    ],
  },
  {
    title: 'Technical data',
    body: [
      'To stop abuse, your IP address is held in the server’s memory for up to one hour to count requests, then discarded. It is not written to a database. Our hosting and network providers (Render and Cloudflare) process IP addresses and request metadata in their own server logs under their own policies.',
    ],
  },
  ...(ACCOUNTS_ENABLED
    ? [
        {
          title: 'Signing in and your account',
          body: [
            'Signing in is optional and free. You can use Google sign-in or an email link; there are no passwords. For the account we store your email address, the sign-in method, your plan, the dates of creation and last sign-in, and, for each device you are signed in on, a hashed session token.',
            'If you sign in with Google, Google tells us your email address and a stable account identifier; we receive nothing else from your Google account. If you use an email link, the link is valid for 15 minutes, works once, and only its hash is stored. The email is sent through Scaleway, a transactional email provider in the EU.',
          ],
        },
        {
          title: 'Saved history (paid plan)',
          body: [
            'On the paid plan you can save an assessment result to your history. We store the result (ratings, summary, recommendations), the role, the date and an optional label you give it. We do not store the text you wrote, and we remove the quoted excerpts of your text from the result before saving. History can be viewed and printed; it cannot be downloaded or imported.',
            'You can delete any saved result at any time from the History page.',
          ],
        },
        {
          title: 'Company profile (paid plan)',
          body: [
            'On the paid plan you can describe your company: size, type, team structure, how performance is judged there, and a free-text description. We store it with your account and send it to the AI model together with your self-assessment, so the assessment fits your kind of organization. We do not share it with anyone else. You can edit or clear it at any time on the Company page.',
          ],
        },
        {
          title: 'Achievements log (paid plan)',
          body: [
            'On the paid plan you can keep a log of what you did and what changed because of it: a date, your text, an optional area and an optional before/after value. Nothing is stored until you accept storage on the Achievements page. Entries are stored with your account until you delete them or ask us to erase your data, and are visible only to you. They are sent to the AI model only if you insert them into a self-assessment and submit it. A reminder asks what you did recently at most once every 30 days; the date you dismissed it is stored.',
          ],
        },
        {
          title: 'Growth plan (paid plan)',
          body: [
            'On the paid plan you can pick a target role and level and adopt goals for the areas where you want to grow. We store only that target, your adopted goals and whether each is done. The comparison between your latest saved result, the target level and your achievements is calculated when you open the page and is not stored. If you press “Suggest next steps”, the expectation for that area, your latest saved result for it and the achievements you ticked are sent to the AI model once to produce suggestions; nothing is stored from that request unless you adopt a suggestion as a goal.',
          ],
        },
        {
          title: 'Email reminders (paid plan, optional)',
          body: [
            'If you turn reminders on, we store the date you agreed, how often you set goals, the months in which your company runs performance reviews (if you gave them), and a log of which kind of reminder we sent and when. We use this to avoid sending the same reminder twice.',
            'Reminders are sent through our EU email provider, Scaleway. They contain only counts and a link, never the text of your goals or achievements. Every email has a link that turns reminders off, and you can turn them off on the Growth page at any time. They are off until you turn them on.',
          ],
        },
        {
          title: 'What is kept in your browser',
          body: [
            'When you are signed in, your browser holds one cookie that keeps you signed in (a refresh token, HttpOnly, sent only to our API, valid for 30 days or until you sign out). It is strictly necessary for the sign-in and not used for tracking.',
            'Two small items are kept in local storage: a marker that tells the page whether to look for a session, and, if you were not signed in when you got a result, that unsaved result for up to one hour so you can save it after signing in. Signing out removes the marker; the unsaved result is removed after saving or after one hour.',
          ],
        },
        {
          title: 'Where your data is stored, and for how long',
          body: [
            'Account data and saved history are stored in a PostgreSQL database hosted by Neon in Frankfurt (EU). The application runs on Render in Frankfurt, with Cloudflare in front for DNS.',
            'We keep an account until you ask us to erase it. Encrypted database backups are kept for 4 weeks, so erased data can remain in backups for up to that time and is then gone. We do not automatically delete inactive accounts.',
          ],
        },
        {
          title: 'Payments (paid plan)',
          body: [
            'Paid plans are sold by our reseller Paddle.com, the Merchant of Record. Paddle collects your payment details, name, billing country and tax information directly and handles them under its own privacy policy; we never see your card or bank details. We receive your email, the plan you bought, the status and dates of the subscription, and Paddle’s customer and subscription identifiers, so we can give you access and handle refunds.',
          ],
        },
        {
          title: 'Who processes data for us',
          body: [
            'Render (hosting, EU), Neon (database, EU), Cloudflare (DNS and network), Scaleway (sign-in emails, EU), Paddle (payments and invoicing for the paid plan, as Merchant of Record), GitHub (stores weekly encrypted database backups that it cannot read), Google (sign-in, only if you choose it), and the AI provider that generates your assessment (see above; it may process data outside the EU/EEA). Each handles data under its own terms and our agreements with it.',
          ],
        },
      ]
    : []),
  ...(ANALYTICS_ENABLED
    ? [
        {
          title: 'Visit statistics',
          body: [
            `To see how many people use the site, we use ${ANALYTICS_PROVIDER}, a privacy-focused analytics service. It sets no cookies and does not use local storage or fingerprint you across sites. It records page views, referrer (for example LinkedIn), approximate country, browser/device type and a count of completed assessments. It never receives your self-assessment text, your results, or any account data, and it honours your browser’s Do Not Track setting. Data is aggregated and cannot be used to identify you.`,
          ],
        },
      ]
    : []),
  {
    title: 'Feedback',
    body: [
      'You can email the author from the Feedback page; that opens your own email app and nothing passes through this app. If a feedback form is shown instead, the message you type (and your email, only if you choose to add it) is sent from your browser to a third-party form service that forwards it by email to the author. This app’s server does not receive or store it, and your assessment text and result are never attached. Please do not include confidential or personal information. The form provider processes the message under its own privacy policy, and the author keeps it only as long as needed to read and reply; ask for deletion via the contact link below.',
    ],
  },
  {
    title: 'Your GDPR rights',
    body: ACCOUNTS_ENABLED
      ? [
          'The legal basis for generating your assessment and, if you sign in, for your account and saved history is performing the service you ask for (Art. 6(1)(b) GDPR). For abuse prevention and security it is our legitimate interest (Art. 6(1)(f)).',
          `You can ask for a copy of the data we hold about your account, ask us to correct it, or ask us to erase it, by writing to ${PRIVACY_EMAIL} from the email address of your account. We handle these requests by hand and aim to answer within 30 days. You can delete individual saved results yourself at any time. You may also complain to your national data protection authority.`,
          'Without an account we hold no personal data about you that could be accessed, corrected or erased.',
          `The data controller is ${CONTROLLER}.`,
        ]
      : [
          'The legal basis for processing your input is performing the service you ask for (Art. 6(1)(b) GDPR) and, for abuse prevention, our legitimate interest (Art. 6(1)(f)).',
          'Because we do not keep your content, we hold no personal data about you that could be accessed, corrected, exported or erased. If you believe we hold something about you anyway, or you have any question, contact us and we will respond. You may also complain to your national data protection authority.',
        ],
  },
  {
    title: 'Not an HR system',
    body: [
      'This is a coaching and rehearsal tool. Results are generated by an AI model, may be wrong, and should not be used as the sole basis for any employment decision.',
    ],
  },
]

export default function Privacy() {
  return (
    <div className="min-h-[calc(100vh-4rem)] bg-slate-50">
      <Nav />
      <main className="max-w-3xl mx-auto px-4 py-6" data-testid="privacy-page">
        <h1 className="text-2xl font-medium mb-1">Privacy &amp; GDPR</h1>
        <p className="text-sm text-slate-600 mb-6">
          How this app handles your data. This page describes what the software actually does; it is
          not legal advice or a certification.
        </p>
        <div className="space-y-6">
          {SECTIONS.map(s => (
            <section key={s.title}>
              <h2 className="text-base font-medium mb-1">{s.title}</h2>
              {s.body.map((p, i) => (
                <p key={i} className="text-sm text-slate-700 mb-2">{p}</p>
              ))}
            </section>
          ))}
          <section>
            <h2 className="text-base font-medium mb-1">Contact</h2>
            <p className="text-sm text-slate-700">
              Questions or requests:{' '}
              {ACCOUNTS_ENABLED ? (
                <a className="underline" href={`mailto:${PRIVACY_EMAIL}`}>{PRIVACY_EMAIL}</a>
              ) : (
                <a className="underline" href={CONTACT} target="_blank" rel="noreferrer">open an issue on GitHub</a>
              )}
              . The source code is public, so you can verify the claims above.
            </p>
          </section>
        </div>
      </main>
    </div>
  )
}
