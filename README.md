# SS Steel Solutions

Desktop app (Python, PySide6) with a Supabase backend. See `PROJECT_GUIDE.docx` for an overview.

## Run

1. `pip install -r requirements.txt`
2. Create `.env` in the project root (never commit it):

   ```
   SUPABASE_URL=...
   SUPABASE_KEY=...
   ```
3. `python main.py`

Tests: `python -m pytest -q`

## Database

Run these in the Supabase SQL Editor.

- **Existing project (already up to step16):** run `database/step17_stock_invoice_cutting_fixes.sql`, then steps 18 to 25 in order.
- **Existing project (already up to step17):** run steps 18 to 25 in order.
- **Existing project (already up to step18):** run steps 19 to 25 in order.
- **Existing project (already up to step19):** run steps 20 to 25 in order.
- **Existing project (already up to step20):** run steps 21 to 25 in order.
- **Existing project (already up to step21):** run steps 22 to 25 in order.
- **Existing project (already up to step22):** run steps 23 to 25 in order.
- **Existing project (already up to step23):** run steps 24 and 25 in order.
- **Existing project (already up to step24):** run `database/step25_admin_cleanup_low_stock_reset.sql`.
- **New project:** run `database/schema.sql`, then `step2` to `step25` in number order, then `supabase/feedback.sql`.

The first admin is set by hand (see the comment at the top of `step3_order_and_admin_accounts.sql`).
New admins can only be set by hand in the Supabase dashboard; the app has no admin request option.

### After running step17

Older approvals reduced kg but not pieces. In the **Stock** tab, check each product and correct
**Pieces** (and kg where an approved order was deleted earlier). Saving the correct values also
resets the weight per piece used for later sales.

## Orders (admin)

Orders are split into Pending, Approved, Prepared, Delivered, Rejected / Cancelled and All orders.
Open them from the sidebar or the tabs above the table. After an action, the panel follows the
order to its new section.

## Stock rules

- The **INWARD STOCK** panel records supplier receipts and purchase rates; it does not change
  inventory quantities. Update pieces and weight in **Stock**.
- Adding a product with opening stock records its initial receipt automatically. Supplier, heat
  number, and purchase rate are required; editing the product later does not add another receipt.
- *Pieces* means whole pieces left. Selling part of a piece removes it from the whole-piece count.
- A customer cart is submitted as one order with multiple product lines. Approving it deducts
  each line from stock and creates one invoice for the combined amount.
