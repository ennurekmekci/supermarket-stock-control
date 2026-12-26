# Supermarket Stock Control System

CSE305 Software Engineering — Agile team project.

## Team

- Seda Sarıcalı
- Ennur Ekmekçi
- Berra Naz Uğuz

## Current Status

Implemented:
- Django project, SQLite configuration, and initial migrations.
- Custom Employee model and employee administration.
- Application login and logout.
- Active-account checks and authenticated dashboard access.
- Category listing, creation, and updating.
- Required category fields and unique category codes.
- Automated authentication and category acceptance tests.

- Sprint 1: products, suppliers, purchase orders with manager approval,
  goods receiving, stock and batch expiration views.
- Sprint 2: shelf transfers, sales, damage records and stock removals.

The AI agent, physical stock counts and stock adjustments are planned for
later sprints.

## Requirements

- Python 3.13
- Git
- Access to this private GitHub repository

Package versions are recorded in requirements.txt.

## First-Time Setup — Windows PowerShell

Accept the repository invitation before cloning.
Run these commands one at a time from the folder where you want
to keep the project:

```powershell
git clone https://github.com/ennurekmekci/supermarket-stock-control.git
cd supermarket-stock-control
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

When creating the local administrator, provide a username,
employee number, full name, and a strong password.

Open http://127.0.0.1:8000/admin/ and sign in with the account
you created.

A superuser account provides technical administration access.
The Employee role defaults to Staff; it does not automatically
become Manager.

## Running an Existing Local Installation

From the project folder:

```powershell
.\.venv\Scripts\python.exe manage.py runserver
```

## Local Data

Each developer uses a separate local SQLite database.
Database contents and passwords are not shared through Git.

The .venv directory, db.sqlite3, and local environment files
are excluded by .gitignore. Migration files are tracked.

## Development Settings

The current settings are for local development, with DEBUG
enabled and a development-only fallback secret key.
These settings are not a production deployment configuration.

## Application Use

Open http://127.0.0.1:8000/ and sign in with a local employee account.

For categories:
1. Select Manage categories from the dashboard.
2. Select Create category.
3. Enter a unique code, name, and description, then save.
4. Select Edit beside a category to update it.

Duplicate category codes and empty required fields are rejected.
A category can exist before any products are registered.

## Automated Verification

Run from the project folder:

```powershell
.\.venv\Scripts\python.exe manage.py test inventory --verbosity 2
```

Tests use a separate test database and do not modify local application data.

## Product Management

Select Manage products from the dashboard.

- Use Register product to enter a unique barcode, name, category,
  unit of measure, selling price, minimum stock level, and
  expiration-tracking requirement.
- Select Edit beside a product to update its details.
- An existing category is required.
- Duplicate barcodes and negative prices or stock thresholds
  are rejected. Zero prices and thresholds are allowed.
- Products can be registered before stock is received.
- Registering or updating a product does not add stock.

## Stock and Batch Visibility

- Select View stock to inspect on-hand, damaged, and saleable
  quantities for each batch and location, plus product totals.
- Products without stock balances appear with zero totals.
- Select View batch expiration information to see batches ordered
  by expiration date, with undated batches last.
- A batch remains valid through its expiration date and becomes
  expired the following day.
- Expired batches have zero saleable quantity but remain included
  in physical stock until removal is recorded.
- For non-expired batches, saleable quantity equals on-hand
  quantity minus damaged quantity.
- These pages display stock; they do not change quantities.

## Supplier Management

Select Manage suppliers from the dashboard.

- Use Create supplier to enter a unique supplier code,
  business name, contact phone, and valid email address.
- Supplied products may be selected immediately or assigned later.
- A supplier can be registered without products or purchase orders.
- Select Edit beside a supplier to update its details and products.
- Duplicate codes, missing required fields, invalid email addresses,
  and invalid product selections are rejected.

  ## Purchase orders

- Open `/orders/` or select “Manage purchase orders” on the dashboard.
- Active employees can create draft orders using a supplier and its products.
- Each line records the product, ordered quantity, and agreed unit purchase price.
- Only active employees with the Manager role can approve orders.
- Approval records the manager and approval time.
- Editing an approved order returns it to Draft and clears its approval.
- Only approved orders can be recorded as Sent.
- Draft and Approved orders can be cancelled.
- Sent orders cannot be edited or cancelled.
- Creating, approving, or sending an order does not add stock.

Verification: 61 automated tests passed, including 24 purchase order tests.

## Goods receiving

- Open a Sent or Partially Received order and select “Receive delivery”.
- Create a receiving location if needed.
- Receipt lines record the order line, batch, location, accepted quantity,
  and actual unit purchase price.
- Expiration dates are required for products with expiration tracking.
- Damaged and expired units cannot be accepted.
- Saving a receipt does not change stock.
- Confirming a receipt adds accepted quantities to stock once.
- Cumulative accepted quantities cannot exceed ordered quantities.
- Partial deliveries leave the order Partially Received.
- Receiving all ordered quantities completes the order.

Manual verification: a 25-unit order was received in deliveries of
10 and 15 units, producing a final stock balance of 25 units.

Automated receiving verification: 18 tests passed.
## Sprint 2 — US-09 shelf transfers

Run migrations and open Dashboard → Shelf transfers. Create a Shelf location
if needed. Choose a stocked storage balance, shelf, planned quantity and reason.
Supply the minimum and target for a new product/shelf pair only. Creating
a task assigns it to you without moving stock. Confirm each physical transfer
once, using the amount actually moved. The remaining quantity reaches zero
when the task is completed. Check both locations under Stock overview.

Run the transfer tests with `python manage.py test inventory.test_transfers`.

## US-10 — Sales

After migration, sign in and open Dashboard → Record sales. Select the actual
shelf and batch, enter a positive quantity and use Add line for additional
items. Confirm sale once. Check Recent sales and Stock overview.
Lines for the same batch and shelf share one saleable limit. A rejected sale
does not change stock. Recorded unit prices are independent of later price edits.
Run the focused tests with `python manage.py test inventory.test_sales -v 2`.

### US-11 · Damaged stock

Damage records identify the employee, time, batch, location, quantity, reason
and unique confirmation number. Damage leaves physical quantities unchanged.
Only undamaged units can be marked. Expired stock stays unsaleable.

From the dashboard, select Record damaged stock, choose a batch and location,
enter a quantity and reason, then confirm. Check Stock overview afterwards.
Run the damage tests with `python manage.py test inventory.test_damage`.

### US-12 · Stock removal

Open Dashboard → Remove damaged or expired stock after damaged or expired units
have been physically taken away. Choose the batch and location, the reason and
the removed quantity, then confirm once.

- Damage: only units already recorded as damaged can be removed.
- Expiration: only an expired batch can be removed. Also enter how many of the
  removed units were already marked as damaged.

On-hand stock decreases by the removed quantity. Damaged stock decreases by the
damaged portion only. Removals are stored separately from sales.
Run the removal tests with `python manage.py test inventory.test_removals`.
