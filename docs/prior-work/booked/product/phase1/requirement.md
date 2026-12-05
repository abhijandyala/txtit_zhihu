# Phase 1 Requirement: Signup + onboarding (FLOW Step 1)

Version: phase-1
Goal: Mike logs in, hands over everything about his business on one simple page (details, website, files, optional customer CSV), picks the assistant's voice + name, picks a plan and pays in Stripe test mode. No phone calls, no AI studying yet. See ../overview.md for integrations.

## Functional requirements
- REQ-1 [always] The system shall require Emergent-managed Google login before any onboarding page is shown.
- REQ-2 [unwanted] If a visitor is not logged in, then the system shall show the landing page with a "Get started" button.
- REQ-3 [always] The system shall show one onboarding page with fields: your name, business name, cell phone, company website.
- REQ-4 [unwanted] If cell phone is not a valid phone number, then the system shall show "Enter a valid phone number" under the field.
- REQ-5 [unwanted] If the website is not a valid URL, then the system shall show "Enter a valid website, like mikesplumbing.com" under the field.
- REQ-6 [always] The system shall accept website input without "https://" and store it normalized with "https://" (interpreted).
- REQ-7 [event] When the owner uploads business files (price list, brochure, warranty sheet, service menu), the system shall store each file in Emergent Object Storage.
- REQ-8 [always] The system shall accept PDF, PNG, JPG, JPEG, WEBP, HEIC, DOCX, TXT files up to 15 MB each, max 10 files (interpreted).
- REQ-9 [unwanted] If a file is an unsupported type or over 15 MB, then the system shall reject it with "This file type or size isn't supported".
- REQ-10 [event] When the owner removes an uploaded file, the system shall remove it from the list.
- REQ-11 [optional] Where the owner uploads a customer CSV, the system shall parse it into contacts with name, phone, email, type (past customer / open quote), notes.
- REQ-12 [event] When a CSV is parsed, the system shall show "Imported N customers" with a preview of the first 5 rows.
- REQ-13 [unwanted] If the CSV has no name column or no phone/email column, then the system shall show "We couldn't read this file. Download the sample CSV to see the format."
- REQ-14 [unwanted] If a CSV row has neither phone nor email, then the system shall skip that row and count it in "N rows skipped".
- REQ-15 [always] The system shall offer a downloadable sample customer CSV with synthetic data.
- REQ-16 [always] The system shall let the owner skip the customer CSV with a "Skip for now" option.
- REQ-17 [always] The system shall let the owner pick an assistant voice from at least 4 presets, default "Friendly and calm".
- REQ-18 [always] The system shall let the owner type the assistant's name, default "Ava".
- REQ-19 [always] The system shall show three plans: "$99/month", "$10 per booked job", "$19 founding member".
- REQ-20 [event] When the owner picks "$99/month", the system shall open a Stripe test-mode Checkout for a $99 monthly subscription.
- REQ-21 [event] When the owner picks "$19 founding member", the system shall open a Stripe test-mode Checkout for a $19 one-time payment.
- REQ-22 [event] When the owner picks "$10 per booked job", the system shall activate the plan without charging now and label it "Billed $10 per booked job" (interpreted).
- REQ-23 [event] When Stripe confirms payment, the system shall mark the plan "Paid" on the account.
- REQ-24 [unwanted] If the owner cancels or the payment fails, then the system shall show "Payment not completed" with a "Try again" button.
- REQ-25 [always] The system shall set the plan amount on the server, never from the browser.
- REQ-26 [event] When onboarding is complete, the system shall show "You're all set. Next, Ava will study your website and files." with a "Coming next" label (interpreted).
- REQ-27 [event] When onboarding is complete, the system shall send a welcome email via Resend to the owner's login email.
- REQ-28 [unwanted] If the welcome email fails, then the system shall still complete onboarding and log the error.
- REQ-29 [state] While onboarding is incomplete, the system shall save progress so a reload keeps entered data.
- REQ-30 [always] The system shall show a returning owner their saved business, files, contact count, voice, name and plan status.
- REQ-31 [always] The system shall keep a CHANGELOG.md in the repo updated each phase.

## Quality requirements
```
Q-1  Tag: Security.Isolation
     Scale: other owners' businesses/files/contacts visible to a logged-in owner
     Meter: API calls with owner B's session against owner A's ids, 5 trials
     Must: 0
     Plan: 0
Q-2  Tag: Payments.Integrity
     Scale: plans marked Paid without a confirmed Stripe session
     Meter: tamper with amount/plan in request, revisit success URL without paying, 3 trials
     Must: 0
     Plan: 0
Q-3  Tag: Data.Durability
     Scale: uploaded files/contacts missing after reload
     Meter: upload 3 files + CSV, reload, 3 trials
     Must: 0
     Plan: 0
Q-4  Tag: Usability.Time
     Scale: minutes for a first-time owner to finish onboarding unaided
     Meter: human
     Must: 6 (estimate)
     Plan: 3
Q-5  Tag: Performance.Upload
     Scale: seconds to upload a 5 MB PDF
     Meter: browser timing, 3 trials
     Must: 10
     Plan: 4
Q-6  Tag: Device.Responsive
     Scale: layout breaks at 390px and 1440px widths
     Meter: screenshots
     Must: 0
     Plan: 0
```

## Follow-up 1a: Jev CSV row sorting
- REQ-32 [event] When a customer CSV is imported, the system shall use Jev to classify each row as past_customer or open_quote when the CSV has no type column or the value is blank/unclear.
- REQ-33 [event] When a customer CSV is imported, the system shall use Jev to flag junk rows (test/fake/spam entries like "asdf", "test test", obvious placeholder numbers).
- REQ-34 [always] The system shall keep junk-flagged rows out of the contact list and show "N rows flagged as junk" with a list the owner can review.
- REQ-35 [event] When the owner taps "Keep" on a junk-flagged row, the system shall add it to contacts.
- REQ-36 [always] The system shall keep an explicit valid type column value from the CSV instead of the Jev guess.
- REQ-37 [unwanted] If Jev fails or times out, then the system shall import rows with type from the CSV or "past_customer" default, flag nothing, and show "Auto-sorting unavailable, imported as-is".
- REQ-38 [always] The system shall show the type for each previewed row with a small "auto-sorted" tag when Jev chose it.
