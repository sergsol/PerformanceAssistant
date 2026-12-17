// Facts shared by the pricing, terms, refund and privacy pages. Keep in sync with Paddle settings.
export const SELLER = {
  name: 'Testing Serhii Soloshchenko',
  nip: '5223234453',
  address: 'ul. Ogniowa 4/52, Warszawa, Poland',
  email: 'hello@performcompass.com',
  privacyEmail: 'privacy@performcompass.com',
}

export const LEGAL_UPDATED = '17 December 2026'
export const REFUND_DAYS = 30

export interface Plan {
  id: string
  name: string
  price: string
  pln: string
  kind: string
  note: string
}

// Draft prices; final prices are set in Paddle once its pricing answer for small products is in.
export const PLANS: Plan[] = [
  { id: 'monthly', name: 'Plus, monthly', price: '€6.99', pln: '29 zł', kind: 'Subscription, renews every month', note: 'Cancel any time; access continues to the end of the paid period.' },
  { id: 'yearly', name: 'Plus, yearly', price: '€49', pln: '199 zł', kind: 'Subscription, renews every year', note: 'Cancel any time; access continues to the end of the paid period.' },
  { id: 'pass', name: '3-month pass', price: '€14.99', pln: '59 zł', kind: 'One-time payment, no renewal', note: 'Access for 3 months. Pay with BLIK, card or other local methods.' },
]

export const FREE_FEATURES = [
  'Role and level assessment against the scorecard, with ratings, summary and recommendations',
  'No account needed; nothing you type is saved',
  'Print your result',
]

export const PLUS_FEATURES = [
  'Everything in the free tier',
  'Saved history of your results, with printing',
  'Company profile used to tailor the assessment',
  'Achievements log with a gentle reminder',
  'Growth plan comparing your result with a target role and level',
]
