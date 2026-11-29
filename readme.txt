
# Campus Resource & Lab Management Portal

A role-based full-stack web application built with **Python (Flask)**, **SQLite**, and **Bootstrap 5** to digitize college laboratory equipment reservations and inventory tracking.

## Key Features
- **Role-Based Authentication:** Secure password hashing and separate dashboards for Students and Lab In-Charges.
- **Real-Time Inventory Control:** Automated stock deduction on approval and restoration upon hardware return.
- **Conflict Prevention:** Blocks duplicate active bookings for the same student, resource, and time slot.
- **Catalog Filtering & CSV Reporting:** Students can filter hardware by category, and admins can export audit logs as `.csv` files.

## Database Schema (3NF)
- `User(id, name, email, password_hash, role)`
- `Resource(id, name, category, total_qty, available_qty)`
- `Booking(id, user_id [FK], resource_id [FK], date, time_slot, purpose, status, created_at)`
