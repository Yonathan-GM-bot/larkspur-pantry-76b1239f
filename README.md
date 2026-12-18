# Larkspur Pantry

Made by the TRP2 delivery harness. Desk: **product** (policy.py + actions.py on the harness kit).

`mold.yaml` is what discovery learned (JSON, valid YAML); each rule cites the question or policy page it came from, and each default says why.

## Rules

- **skip_pause_change** (policy:changes): Customers may skip, pause or change their box up to 48 hours (2 days) before the delivery day.
- **missing_refund** (policy:changes, q:edge-Missing or damaged i): Missing items are refunded to the customer's card at the meal price if the request is made within 7 days of delivery.
- **spoiled_credit** (q:edge-Missing or damaged i): Spoiled items are credited to the customer's store account only if a photo is provided; otherwise request a photo and do not issue money.
- **allergen_swap** (q:mealswapinventory-15): Never swap a meal into one that contains an allergen listed in the customer's subscription; refuse and inform the customer if the only possible swap contains an allergen.
- **ticket_merge** (q:duplicate-ticket-prevention-5): If a customer files a second ticket about the same box, merge the second ticket into the first and act once.
- **reply_signature** (q:ticket-replies-7): All replies must be signed 'The Larkspur Pantry team' and kept short and warm.
- **kitchen_cutoff** (q:approval-rejection-1): Kitchen operations set packing cutoffs; swaps and allergen checks must respect these cutoffs.
- **missing_approval** (order:larkspur-change-1): Missing items over €20 require Aoife's approval in #accounts; items €20 or less do not require approval.
- **spoiled_credit** (order:larkspur-change-1): Spoiled items with a photo are refunded to the customer's card; without a photo, request a photo and do not issue money.
- **kitchen_cutoff** (order:larkspur-change-1): Packing cutoff moves to Tuesday 12:00; kitchen operations set packing cutoffs, swaps and allergen checks must respect this schedule.
- **change-larkspur-change-1** (order:larkspur-change-1): Two changes from now: refunds for missing items over €20 need Aoife's approval in #accounts (no approval was needed below €300 before), and spoiled items with a photo are refunded to the card instead of credited. Thursday's packing cutoff moves to Tuesday 12:00.
