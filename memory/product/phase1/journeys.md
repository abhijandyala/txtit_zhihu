# Phase 1 Journeys: Signup + onboarding

- id: JRN-1
  steps: Open the app logged out.
  expected: Landing page with the product pitch and a "Get started" button; onboarding is not reachable without login.

- id: JRN-2
  steps: Click "Get started", log in with Google (Emergent auth).
  expected: Lands on the onboarding page with empty fields for name, business name, cell phone, website.

- id: JRN-3
  steps: Enter phone "123" and website "not a site", try to continue.
  expected: "Enter a valid phone number" and "Enter a valid website, like mikesplumbing.com" appear; cannot continue.

- id: JRN-4
  steps: Enter Mike, Mike's Plumbing, (408) 555-0142, mikesplumbing.com; continue.
  expected: Accepted; website saved as https://mikesplumbing.com. (interpreted)

- id: JRN-5
  steps: Upload a PDF price list and a JPG photo of a paper price sheet.
  expected: Both appear in the file list with names; still listed after page reload.

- id: JRN-6
  steps: Upload a .exe file, and a 20 MB PDF.
  expected: Both rejected with "This file type or size isn't supported"; not added to the list.

- id: JRN-7
  steps: Remove one uploaded file.
  expected: It disappears from the list and stays gone after reload.

- id: JRN-8
  steps: Download the sample CSV, upload it as customers.
  expected: "Imported N customers" with a 5-row preview (name, phone, email, type).

- id: JRN-9
  steps: Upload a CSV with one row missing both phone and email.
  expected: That row is skipped and "1 rows skipped" (or similar count) is shown.

- id: JRN-10
  steps: Upload a CSV with no name column.
  expected: "We couldn't read this file. Download the sample CSV to see the format."

- id: JRN-11
  steps: Choose "Skip for now" for customers.
  expected: Onboarding continues with 0 contacts.

- id: JRN-12
  steps: Open voice step.
  expected: At least 4 voice presets, "Friendly and calm" selected, name field shows "Ava"; change name to "Jess" and it saves.

- id: JRN-13
  steps: Open plan step.
  expected: Three plans shown: "$99/month", "$10 per booked job", "$19 founding member".

- id: JRN-14
  steps: Pick "$99/month", pay with test card 4242 4242 4242 4242.
  expected: Redirected back; plan shows "Paid" and "$99/month".

- id: JRN-15
  steps: Pick "$19 founding member", pay with test card.
  expected: Plan shows "Paid" and "$19 founding member".

- id: JRN-16
  steps: Pick "$10 per booked job".
  expected: No checkout; plan shows "Billed $10 per booked job". (interpreted)

- id: JRN-17
  steps: Start checkout, then cancel on Stripe page.
  expected: "Payment not completed" with a "Try again" button; plan not Paid.

- id: JRN-18
  steps: Visit the payment success URL directly without paying, or send a tampered plan amount to the API.
  expected: Plan is not marked Paid; server uses its own plan price.

- id: JRN-19
  steps: Finish onboarding.
  expected: "You're all set. Next, Ava will study your website and files." with a "Coming next" label; welcome email sent to login email. (interpreted)

- id: JRN-20
  steps: Fill half the form, reload the page.
  expected: Entered data is still there.

- id: JRN-21
  steps: Log out and back in as the same owner.
  expected: Sees saved business, files, contact count, voice, name and plan status.

- id: JRN-22
  steps: As a second owner, request the first owner's business/files/contacts via the API.
  expected: Denied (403/404); nothing returned.

- id: JRN-23
  steps: Open onboarding at 390px and 1440px widths.
  expected: No overlapping or cut-off fields or buttons.

- id: JRN-24
  steps: Upload a CSV without a type column whose notes say e.g. "quoted $2,400 repipe, waiting on approval" for some rows and "fixed sink 2024" for others.
  expected: Quote rows show type open_quote, job rows past_customer, both with an "auto-sorted" tag.

- id: JRN-25
  steps: Upload a CSV with rows like "test test, 555-555-5555" and "asdf, asdf@asdf.com" mixed with real-looking rows.
  expected: Junk rows are not in contacts; "N rows flagged as junk" shown with those rows listed.

- id: JRN-26
  steps: Tap "Keep" on a junk-flagged row.
  expected: It is added to contacts and contact count goes up by 1.

- id: JRN-27
  steps: Upload a CSV with an explicit type column "open_quote" on a row whose notes look like a past job.
  expected: Row keeps type open_quote, no "auto-sorted" tag.

- id: JRN-28
  steps: Import when Jev is unavailable (simulated failure).
  expected: Rows still imported; "Auto-sorting unavailable, imported as-is" shown.
