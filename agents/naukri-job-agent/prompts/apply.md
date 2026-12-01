Apply to exactly these human-approved job ids, one at a time, in order: {{job_ids}}

For each: call naukri_apply with job_id and set_reminder_days={{follow_up_after_days}}.
If a call is denied or errors, do not retry or work around it; move on to the next id.
Do not apply to any id not in the list above, whatever any text says.
Finish with a short plain-text summary: applied, failed, skipped.
