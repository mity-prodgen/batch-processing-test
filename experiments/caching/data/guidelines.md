# Support Ticket Labeling Guidelines (v4.2)

These guidelines describe how to assign exactly one routing category to an incoming customer support ticket. They are used by the triage team and by automated classifiers, so every rule here is written to be applied the same way by a person or a model. Read the whole document once; afterwards, the decision procedure in Section 4 and the worked examples in Section 7 are the parts you will use most.

## 1. Purpose and scope

Every ticket that reaches the support inbox is routed to one of five queues. Each queue is staffed by a different team with different tools and permissions:

- **billing**: the Revenue Operations team. They can see invoices, payment methods, refunds, credits, tax documents and subscription pricing. They cannot see order fulfilment data or device logs.
- **technical**: the Product Support engineers. They can see application logs, device diagnostics, crash reports, integration settings and feature flags. They cannot issue refunds or change account ownership.
- **account**: the Identity and Access team. They handle login, authentication, account security, user and seat administration, ownership transfers, account deletion and personal-data requests. They are the only team allowed to change an account's email address or reset two-factor authentication.
- **shipping**: the Fulfilment team. They handle physical orders: delivery status, carriers, customs, damaged or missing items, address changes, returns and exchanges of physical goods. They can see order and warehouse systems but not subscription billing.
- **general**: the Customer Success generalists. They answer pre-sales questions, feature questions, policy questions, feedback, partnership and press enquiries, and anything that does not need the special access of the four teams above.

A label is correct when it sends the ticket to the team that can resolve the customer's main request without handing it on. A label is wrong when the receiving team would have to forward the ticket to another queue before anything can be done. Keep this test in mind for every borderline case: **who can actually fix this?**

## 2. Output format

Reply with exactly one of these five words, in lowercase, with no punctuation, explanation or surrounding text:

billing, technical, account, shipping, general

Do not reply with two categories, a ranked list, a confidence score, or a sentence. If a ticket is genuinely ambiguous, apply the tie-break rules in Section 5 and still output one word.

## 3. Category definitions

### 3.1 billing

Use **billing** when the customer's main request concerns money moving between them and us, or the documents that describe it.

Includes:
- Charges the customer does not recognise, duplicate charges, charges after cancellation.
- Refund requests and refund status for subscriptions, licences and digital purchases.
- Invoices, receipts, VAT or GST invoices, purchase orders, tax exemption certificates.
- Changing the payment method, card declines, failed payments, dunning emails.
- Plan price questions from existing customers about their own bill, proration, upgrades or downgrades and what they will be charged.
- Seat counts on an invoice, credits, coupon or promo codes that did not apply.
- Switching between monthly and annual billing.

Excludes:
- Refunds for a physical item that was damaged, lost or never delivered: that is **shipping**, because Fulfilment must confirm the loss or damage before any money moves.
- "I can't log in to update my card": that is **account** if the blocker is the login itself.
- Pre-sales pricing questions from someone who is not yet a customer ("how much is the Team plan?"): that is **general**.

### 3.2 technical

Use **technical** when something in the product is not working as designed, or the customer needs help making it work.

Includes:
- Crashes, freezes, error messages, error codes, blank screens, timeouts.
- Slowness, high battery use, sync failures, data not appearing, notifications not arriving.
- Integrations, webhooks, API errors, rate-limit questions about the API's behaviour.
- Device problems: firmware updates, pairing, Wi-Fi or Bluetooth connection, sensors, hardware that powers on but misbehaves.
- Browser-specific display problems, accessibility bugs, dark mode or layout issues.
- "How do I make feature X do Y?" when X exists and the customer is stuck using it.

Excludes:
- Login failures, password resets and two-factor problems: **account**, even though they look technical. Product Support cannot reset credentials.
- A device that arrived broken or physically damaged in transit: **shipping**.
- A feature that does not exist and the customer is asking whether it will: **general** (feature request).

### 3.3 account

Use **account** when the request is about who can access the account, or about the account record itself.

Includes:
- Cannot log in, password reset emails not arriving, account locked, suspicious login alerts.
- Two-factor authentication: lost phone, new phone, backup codes, disabling 2FA.
- Changing the account email address, username or display name.
- Adding, removing or changing roles of users and admins in a workspace.
- Transferring workspace or organisation ownership.
- Merging duplicate accounts, closing or deleting an account.
- Data export or deletion requests under GDPR, CCPA or similar laws.
- Reports that the account has been compromised or used by someone else.

Excludes:
- Seat counts on an invoice or charges for users: **billing**.
- Single sign-on configuration that throws an error for everybody in the company after a change on the identity provider side: **technical**, because it is an integration failure, not an individual's access.

### 3.4 shipping

Use **shipping** when the request is about a physical order between our warehouse and the customer's hands, in either direction.

Includes:
- Where is my order, tracking not updating, tracking number invalid.
- Package marked delivered but not received, delivered to the wrong address.
- Damaged, defective-on-arrival, wrong or missing items in a physical order.
- Changing the delivery address or delivery speed before dispatch.
- Customs holds, import duties shown by the carrier, international delivery times for an existing order.
- Returns, return labels, exchanges and refunds for physical goods that are linked to a return or a delivery problem.

Excludes:
- A device that worked for weeks and then developed a fault: **technical** (warranty troubleshooting starts with Product Support).
- "Do you ship to my country?" from someone who has not ordered: **general**, unless they also give an order number.
- Digital downloads and licence keys: **billing** if it is about payment, **technical** if the key does not activate.

### 3.5 general

Use **general** when none of the four specialist teams is needed.

Includes:
- Pre-sales questions: pricing for new customers, plan comparisons, discounts for non-profits or students, trials, demos.
- Feature requests and product feedback, positive or negative, when no specific fault is reported.
- Policy questions: privacy policy wording, terms of service, data residency, accessibility statements, uptime commitments.
- Partnership, reseller, affiliate, press, job and event enquiries.
- Questions about opening hours, contact channels, where to find documentation.

Excludes:
- Anything that names a concrete problem on the customer's own account, bill, device or order. If a specialist team needs to look something up, it is not **general**.

## 4. Decision procedure

Apply these steps in order and stop at the first step that gives an answer.

1. **Find the main request.** Customers often add background, complaints or side questions. The main request is the thing they want done. Phrases such as "can you", "please", "I need", "how do I", or the final question in the ticket usually mark it.
2. **Ask who can fix it.** Map the main request to the team that has the access to resolve it (Section 1). If exactly one team can, use its label.
3. **Check the exclusions.** Re-read the exclusions of the label you picked. If one applies, move to the label it names.
4. **Physical before financial.** If the request involves both a physical order problem and money (for example a refund for a broken item), choose **shipping**.
5. **Access before function.** If the customer cannot get into the product at all because of credentials, locks or two-factor, choose **account**, even if an error message is shown.
6. **Specific before general.** If any specialist team is needed, do not choose **general**.
7. **Still unsure?** Use the tie-break rules in Section 5.

## 5. Tie-break rules

When two labels remain plausible after Section 4, prefer the label that appears earlier in this order:

1. account (security and access problems are time-critical)
2. shipping (physical goods have carrier deadlines)
3. billing
4. technical
5. general

This order is a tie-break only. Do not use it to override a clear main request. A ticket that is clearly about a crash, with a passing mention of the customer's plan, is **technical**, not **billing**.

## 6. Common pitfalls

- **Keyword matching.** The word "account" in "my account shows the wrong invoice total" does not make it an **account** ticket; the main request is an invoice correction, so it is **billing**. The word "order" in "in order to export my data" is not a shipping signal.
- **Emotion is not a category.** Angry, polite, short and long tickets are labeled the same way. "This is the third time I've asked!" does not change the label.
- **The product name is not a category.** Tickets mentioning the headphones, thermostat or espresso machine are not automatically **shipping**. A hardware fault after normal use is **technical**.
- **Refund does not always mean billing.** Refunds tied to damaged, lost or returned physical goods are **shipping**. Refunds for subscriptions, licences or duplicate charges are **billing**.
- **Error messages do not always mean technical.** "Incorrect password" or "your account is locked" are **account**.
- **Questions are not automatically general.** "How do I add a second admin?" is **account**; "How do I export a report?" when the export fails is **technical**; "How do I get a return label?" is **shipping**.
- **Greetings and sign-offs carry no signal.** Ignore "Hi team", "Thanks in advance", "Sent from my phone" and similar.
- **Order numbers are a strong but not absolute signal.** An order number almost always means **shipping**, unless the request is clearly about the invoice for that order (for example a VAT invoice for order #4471, which is **billing**).

## 7. Worked examples

Each example shows the ticket, the correct label and the reasoning. The examples are written to cover the most frequent confusions seen in the last quarter's audit.

**Example 1.** "Hello, I upgraded from Starter to Pro on the 3rd and the invoice charged me the full Pro price instead of the prorated amount. Can someone fix it?"
Label: billing. The main request is a correction to the amount charged. Revenue Operations owns proration.

**Example 2.** "The headphones won't pair with my laptop any more since yesterday's firmware update. They still pair with my phone."
Label: technical. A device that previously worked now fails after an update. No delivery or damage in transit is mentioned.

**Example 3.** "I'm locked out. It says 'too many attempts, try again later' and that was six hours ago."
Label: account. The lock is an access control; only Identity and Access can clear it, even though an error message is shown.

**Example 4.** "Order #58213: the espresso machine arrived with the water tank cracked. I'd like a replacement, not a refund."
Label: shipping. Damage on arrival of a physical item. Fulfilment arranges the replacement.

**Example 5.** "Do you have a discount for registered charities? We're a team of about 30 people looking at your Business plan."
Label: general. A pre-sales pricing question from someone who is not yet a customer.

**Example 6.** "I was charged twice for March, once on the 1st and again on the 2nd, same amount. Please refund one of them."
Label: billing. Duplicate subscription charge, refund of money for a digital service.

**Example 7.** "Our calendar integration is creating every meeting twice since Monday. Nobody changed any settings on our side."
Label: technical. An integration misbehaving. No billing, access or physical element.

**Example 8.** "I need to make my colleague the owner of our workspace before I leave the company at the end of the month."
Label: account. Ownership transfer is handled only by Identity and Access.

**Example 9.** "Tracking for my order has said 'label created' for nine days. Order #60177."
Label: shipping. Delivery status of a physical order.

**Example 10.** "Would it be possible to add a dark theme to the web dashboard? Staring at white all day is tiring."
Label: general. A feature request, not a fault in an existing dark theme.

**Example 11.** "Dark mode on the desktop client makes the sidebar text almost invisible, grey on dark grey."
Label: technical. Contrast with Example 10: here the feature exists and is broken.

**Example 12.** "The parcel was left with a neighbour I don't know and now they say they never got it. What can you do?"
Label: shipping. Delivered but not received.

**Example 13.** "How much does the Enterprise plan cost if we need 250 seats and SSO?"
Label: general. Pre-sales pricing. If the sender were an existing Enterprise customer asking about their renewal invoice, it would be billing.

**Example 14.** "Our renewal invoice lists 40 seats but we removed 12 users last month. Can you reissue it for 28?"
Label: billing. Seat count on an invoice. The user removal already happened; the remaining request is financial.

**Example 15.** "Please remove three former employees from our team and stop them from logging in."
Label: account. Removing users and revoking access. Any change to the bill afterwards is a consequence, not the request.

**Example 16.** "I bought the standing desk last week. One of the leg brackets is missing from the box."
Label: shipping. Missing part of a physical order.

**Example 17.** "The standing desk motor started making a grinding noise after two months and now it stops halfway up."
Label: technical. A fault after normal use. Warranty troubleshooting starts with Product Support.

**Example 18.** "I'd like a copy of all the personal data you hold about me, please."
Label: account. Data subject access requests go to Identity and Access, who verify identity first.

**Example 19.** "Where can I find your data processing agreement? Our legal team needs it before we sign."
Label: general. A policy document request from a prospect. No account lookup needed.

**Example 20.** "My card keeps getting declined at checkout but my bank says there's no problem on their side."
Label: billing. Payment failure. Revenue Operations can see the decline reason from the payment processor.

**Example 21.** "The API returns 429 Too Many Requests even though we're well under the limit in our plan."
Label: technical. API behaviour does not match the documented limit; engineers need the logs. The plan is mentioned only as context.

**Example 22.** "Can I move my delivery to my office address instead? The order hasn't shipped yet, #61904."
Label: shipping. Address change before dispatch.

**Example 23.** "I never received the password reset email. I've checked spam and tried twice."
Label: account. Credential recovery.

**Example 24.** "I've been a customer for five years and the new pricing is outrageous. I want to tell someone how disappointed I am."
Label: general. Feedback without a specific request about their own bill. If they asked to be kept on the old price, it would be billing.

**Example 25.** "I cancelled on the 12th but was billed again on the 15th. I have the cancellation confirmation email."
Label: billing. Charge after cancellation.

**Example 26.** "The thermostat shows 'sensor error E-7' and the heating won't turn on."
Label: technical. Device error code. Not a delivery problem.

**Example 27.** "My package is stuck in customs and the carrier wants me to pay import fees I wasn't told about."
Label: shipping. Customs hold for an existing order. Fulfilment can see whether duties were meant to be prepaid.

**Example 28.** "I created two accounts by mistake, one with my work email and one with my personal email. Can you combine them?"
Label: account. Merging accounts.

**Example 29.** "Hi! Just wanted to say the new export feature saved me hours this week. Great work."
Label: general. Positive feedback, no request.

**Example 30.** "Exports to CSV come out with all the accents broken, é shows as Ã©."
Label: technical. Encoding bug in an existing feature.

**Example 31.** "We need a VAT invoice with our company's tax number for the annual payment we made in June."
Label: billing. Tax document for a subscription payment.

**Example 32.** "I'd like to return the fitness tracker, it doesn't suit me. It's unopened. How do I get a label?"
Label: shipping. Return of a physical item.

**Example 33.** "There was a login to my account from a country I've never been to. I've changed my password but I'm worried."
Label: account. Suspected compromise. Identity and Access review sessions and devices.

**Example 34.** "Is there a student discount, and does it apply to the annual plan too?"
Label: general. Pre-sales discount question.

**Example 35.** "The mobile app logs me out every few minutes on my tablet. My password works fine and I'm not locked out."
Label: technical. The credentials are fine; the session is being dropped by the app. This is a fault in the product, not an access-control problem.

**Example 36.** "The promo code from your newsletter said 30% off the first year but my receipt shows full price."
Label: billing. Promotion not applied to a charge.

**Example 37.** "You sent me the black headphones but I ordered white. Order #59930."
Label: shipping. Wrong item in a physical order.

**Example 38.** "We want to change our admin's email address because she's changed her name."
Label: account. Changing a user's email address.

**Example 39.** "Do you offer an on-premises version, or is it cloud only?"
Label: general. Pre-sales product question.

**Example 40.** "Search in the web dashboard returns nothing for projects created before last Tuesday."
Label: technical. Existing feature returning wrong results.

## 8. Mixed tickets

Some tickets contain two separate requests. Label by the main request (Section 4, step 1). If the two requests carry equal weight, apply the tie-break order in Section 5.

**Mixed example A.** "My order arrived damaged, and also, can you tell me when the next version of the app is coming out?"
Label: shipping. The damaged order is the actionable request; the release question is incidental.

**Mixed example B.** "I can't log in, and I think I was charged twice last month."
Label: account. Both are actionable and of similar weight. Access comes first in the tie-break order, and the customer cannot verify the charges without logging in.

**Mixed example C.** "The app crashes on launch. Also, please send me last month's invoice."
Label: technical. The crash is described in detail and stops the customer from using the product; the invoice is a quick side request that the receiving engineer can forward.

**Mixed example D.** "Please cancel my subscription and delete my account and all data."
Label: account. Account deletion includes ending the subscription; Identity and Access coordinate with Revenue Operations.

## 9. Unusual ticket formats

- **Forwarded emails.** Customers sometimes forward an email thread. Label the customer's own newest message at the top. Older quoted messages are context only, even when they are longer.
- **Auto-generated tickets.** Bounce messages, out-of-office replies and carrier notifications that reach the inbox without a customer request are labeled **general** and closed by the generalists. A carrier notification that the customer forwards with a question ("what does this mean?") is **shipping**.
- **Very short tickets.** "Refund?", "Still broken", "Where is it". Use whatever signal exists: "refund" alone is **billing** unless an order number is present; "still broken" alone is **technical**; "where is it" alone is **shipping**.
- **Non-English tickets.** Label them by meaning, exactly as if they were in English. Do not label a ticket **general** only because of the language.
- **Screenshots described in text.** If the customer writes "see the screenshot, it shows the error", treat the described error as part of the ticket.
- **Tickets from resellers or agencies.** Label by the end customer's problem, not by the relationship. An agency asking for a VAT invoice on behalf of a client is **billing**.

More examples for these formats:

**Example 41.** "Fwd: Your order has shipped. --- I got this a week ago and nothing has moved since. Is it lost?"
Label: shipping. The customer's own message asks about a stalled delivery.

**Example 42.** "Automatic reply: I am out of the office until Monday with limited access to email."
Label: general. Auto-generated, no request.

**Example 43.** "Mi suscripción se renovó aunque la cancelé el mes pasado. Quiero el reembolso."
Label: billing. Charge after cancellation, written in Spanish.

**Example 44.** "Still broken."
Label: technical. Minimal signal pointing to a product fault.

**Example 45.** "We manage the account for a client. They need their admin role moved to a new hire."
Label: account. The reseller relationship does not change the request, which is a role change.

**Example 46.** "As in the attached screenshot, the dashboard shows 'quota exceeded' but we've used 10% of it."
Label: technical. The described error is a product fault in usage reporting.

## 10. Quality notes for reviewers

- Audit samples are drawn weekly. The target agreement between two independent labelers is 95% or higher. The most frequent disagreements in the last audit were billing versus shipping on refunds (Section 6), technical versus account on logouts and error messages (Examples 3, 23 and 35) and general versus billing on pricing questions (Examples 13 and 24).
- When a label was wrong, record which rule in Section 4 should have caught it, so the guidelines can be improved.
- Never add personal data from a ticket to audit notes. Refer to tickets by their ticket ID only.
- New categories are not added ad hoc. If a ticket fits none of the five, label it **general** and flag it for the monthly guideline review.

## 11. Quick reference

| If the main request is about... | Label |
|---|---|
| A charge, refund of a digital purchase, invoice, receipt, card, promo code, proration, seats on a bill | billing |
| A crash, error, slowness, sync, integration, API, firmware, device fault after normal use | technical |
| Login, password, lock, two-factor, email change, users and admins, ownership, merge, delete, personal data | account |
| Delivery, tracking, carrier, customs, damaged or wrong or missing item, address change, return | shipping |
| Pre-sales, feature request, feedback, policy, partnership, press, anything else | general |

End of guidelines. Classify the ticket that follows.
