Call naukri_auth_status and naukri_health_check. Do nothing else.
Reply with one ```json block: {"ok": true|false, "reason": "<short reason if not ok>"}.
ok is true only if the session is logged in and no health check has status fail.
