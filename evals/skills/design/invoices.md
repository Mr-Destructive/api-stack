# Brief: invoices

A small business tool. Customers get invoices, and invoices get paid.

- Resources: customers, invoices (with line items), payments.
- People list invoices for one customer, or by status. That is the common case.
- Accountants also search invoices with nested conditions: any of several statuses, amount ranges, line items for a set of product ids, and date ranges, combined with and/or.
- An invoice can be sent to the customer by email.
- At month end, a user exports one month of invoices as CSV. That can take minutes.
- Money moves here. Creating an invoice and recording a payment must be safe to retry.
- Clients: a web app, a CLI, and AI agents that act for a user.
