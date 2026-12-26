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

- **Existing project (already up to step16):** run `database/step17_stock_invoice_cutting_fixes.sql`, then steps 18 to 22 in order.
- **Existing project (already up to step17):** run steps 18 to 22 in order.
- **Existing project (already up to step18):** run steps 19 to 22 in order.
- **Existing project (already up to step19):** run steps 20 to 22 in order.
- **Existing project (already up to step20):** run steps 21 and 22 in order.
- **Existing project (already up to step21):** run `database/step22_scrap_by_product.sql`.
- **New project:** run `database/schema.sql`, then `step2` to `step22` in number order, then `supabase/feedback.sql`.

The first admin is set by hand (see the comment at the top of `step3_order_and_admin_accounts.sql`).
Later admins apply from **Admin Access** in the customer portal and are approved in **Admin Applications**.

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
- A cutting job removes whole rods from stock. Offcuts of 1 m or more are listed as leftovers;
  shorter ones go to Scrap. Do not save a cutting job for material already deducted by an
  approved order or a manual invoice, or it will be deducted twice.
- A customer cart is submitted as one order with multiple product lines. Approving it deducts
  each line from stock and creates one invoice for the combined amount.
