Background worker entry point (python -m app.worker): polls the PostgreSQL job queue and runs notification, matching, 90-day flagging and anonymisation jobs. Reuses module application services.
