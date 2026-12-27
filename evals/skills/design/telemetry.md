# Brief: telemetry

A service that collects readings from devices.

- Devices send readings in batches of up to 500 at a time.
- Dashboards read one device's readings for a time range and a metric (from, to, metric, resolution).
- Operators want a live view of new readings for one device as they arrive.
- Each device has a small config document that admins update.
- Clients: dashboards in browsers, the devices themselves, and scripts.
