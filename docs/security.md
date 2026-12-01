# Security plan

| Risk | Control | Status |
|---|---|---|
| A student approves their own claim and takes someone's item | `ClaimService._require_staff`; the denied attempt is written to the audit log | Implemented, tested |
| A user reads private details and fakes proof of ownership | `ItemPublicOut` omits private fields for everyone except finder and staff; matching never receives them | Implemented, tested |
| Anonymous or forged requests change data | JWT (HS256) checked by `get_current_user`; passwords hashed with bcrypt | Implemented, tested |
| A non-owner adds photos to an item, or uploads huge files | Only finder or staff; JPEG/PNG/WebP, max 5 MB, max 3 | Implemented, tested |
| Secrets leak through the repository | Settings come from `LAF_*` variables; `.env` is git-ignored | Partly: development default passwords are committed and must be overridden |
| Someone registers with another student's ID and sees items found for them | University SSO or email verification | **Not implemented** |
| Password guessing on `/auth/login` | Rate limiting | **Not implemented** |
| A file with a false content type is uploaded | Inspect the file bytes, not only the declared type | **Not implemented** |
