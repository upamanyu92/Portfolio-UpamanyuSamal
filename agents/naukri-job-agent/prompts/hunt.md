Find new jobs for the user. Read-only: do NOT apply to anything.

Search policy:
- keywords: {{keywords}}
- locations: {{locations}}
- minimum salary (LPA): {{min_salary_lpa}}
- blocked companies: {{blocked_companies}}
- blocked title terms: {{blocked_title_terms}}

Steps:
1. Call naukri_blocked_companies once, and treat it plus the list above as exclusions.
2. For each keyword set, call naukri_auto_hunt (or naukri_search_jobs) for the locations.
3. For promising results, call naukri_get_job and naukri_assess_fit to get a fit score (0-100).
4. Drop anything blocked, below the salary floor, or clearly mismatched.

Finish with ONE ```json block:
{"proposals": [{"job_id": "...", "title": "...", "company": "...", "location": "...",
  "fit_score": 0, "reasoning": "one or two sentences", "url": "..."}]}
Sort by fit_score descending. Include at most 25.
