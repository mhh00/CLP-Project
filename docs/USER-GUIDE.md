# User guide: Employees, IT Support and Administrators

This guide brings together the user instructions from Appendix V of the project report. It describes the prototype as implemented and tested.

> **Demonstration and deployment note:** The screenshots referenced in Appendix V use demonstration records from the test build. They show where tasks are performed; they do not prove that the application has been deployed on the Capital Governorate production network. The standalone guide contains the instructions and figure references, not embedded copies of the report screenshots. The current test deployment uses HTTP through Nginx on host port 8080 unless the deployment administrator has changed the port.

## 1. Roles and access

| Role | Main responsibilities |
|---|---|
| Employee | Create tickets, view and track tickets submitted by their own account, and add comments while a ticket is Open or In Progress. |
| IT Support | View and search the ticket queue, review AI recommendations, provide feedback, update ticket details, assign tickets to IT Support agents, and resolve or reopen tickets. |
| Administrator | Perform IT Support tasks and manage user accounts, login lockouts and audit logs. Re-authentication is required for sensitive administration pages and actions. |

## 2. Manual 1: Employee and IT Support user guide

This section is for Employees and IT Support staff. Employees use the system to report and follow IT problems. IT Support staff review, assign and resolve those requests.

### 2.1 Accessing the system

1. **Open the application address.** Use the internal URL supplied by the system administrator. The current test deployment uses the Nginx proxy on port 8080. The exact host address depends on the machine running the environment. If the administrator has changed the host port, use the updated URL they provide.
2. **Sign in.** Enter your username or registered email address and password, then select **Sign In**. The same sign-in page is used for all three roles.
3. **Sign out when finished.** Use the account menu to sign out. A session expires after two hours, so sign in again if the application returns you to the login page.

Repeated failed sign-in attempts can cause an account or source address to be locked. Contact the system administrator if you believe your account has been locked. Do not share your password or use another person's account.

*Appendix V screenshot reference: Figure 43 — Login page and administrator password verification.*

### 2.2 Employee: submit a support ticket

1. Select **Submit Ticket** from the navigation bar.
2. Enter a clear title. Summarise the issue in a few words, for example, "Unable to print from the office printer".
3. Choose a category and describe the issue. Include the affected device or service, the error message, when the issue started and what you have already tried. Do not include passwords, authentication codes or other sensitive credentials.
4. Attach a file if it helps. Attachments are optional and must be no larger than **5 MB**. Accepted formats are PNG, JPG, PDF, TXT, DOC and DOCX. The system checks the file extension, MIME type and content signature. Changing a file extension does not make an unsupported file acceptable.
5. Submit the ticket and keep its reference. After submission, note the generated TKT reference. Use it when discussing the request with IT Support.

The system may show an initial AI severity suggestion during ticket submission. It is not a confirmed decision. IT Support reviews the recommendation and can correct it.

*Appendix V screenshot reference: Figure 44 — Employee ticket submission form.*

### 2.3 Employee: track a ticket and add a comment

1. Open **Dashboard** or **My Tickets**. The dashboard gives an overview of tickets submitted by your account. Use My Tickets to view your own requests.
2. Find the request. Use the search field or the available status and priority filters to narrow the list. Select the ticket reference or subject to open its details.
3. Review the ticket. Check the current status, priority, assigned agent and activity history. The status values are **Open**, **In Progress** and **Resolved**.
4. Send an update. When the ticket is still Open or In Progress, use the **Communication** area to add a comment. Include information that helps the technician continue troubleshooting.

Employees can view only tickets created by their own account. They cannot change the ticket status, confirm or correct the AI recommendation, or reopen a resolved ticket. Communication is disabled after a ticket is resolved. Contact IT Support if the issue returns.

*Appendix V screenshot references: Figure 45 — Employee dashboard and ticket list; Figure 46 — Ticket details, activity history and communication area.*

### 2.4 IT Support: work from the ticket queue

1. Open the **IT Support dashboard** or **Ticket Queue**. The queue displays tickets across the system, unlike the Employee view, which is limited to the signed-in employee's tickets.
2. Find a ticket. Search by ticket reference or subject and use the status or priority filters to narrow the queue.
3. Open the ticket. Review the description, attachment, activity history and requester details before changing the ticket.
4. Check the assignment. Opening an unassigned ticket assigns it to the signed-in IT Support agent and moves it to **In Progress**. Where reassignment is needed, select an available IT Support agent from the assignment control.
5. Update the ticket. Use the ticket information controls to update the category, priority, assigned agent or status. Changes are saved by the application. Check the ticket activity to confirm the update was recorded.

*Appendix V screenshot reference: Figure 47 — IT Support dashboard and ticket queue.*

### 2.5 IT Support: review the AI severity recommendation

1. Read the full ticket before accepting the recommendation. Review the reported symptoms, affected service and any safety or security information. The AI output is a decision-support suggestion, not a replacement for staff judgement.
2. Check the assessment panel. The panel displays the suggested severity and confidence. It may also display a review notice or a safety warning when the recommendation needs additional attention.
3. Record your feedback. Select **Correct** when the recommendation matches your assessment. Select **Incorrect** when it does not, then provide the corrected severity when prompted.
4. Continue the support workflow. Use the ticket controls to set the appropriate priority and status, assign the ticket to an IT Support agent and document relevant actions in the activity or communication area.

The feedback is retained for later evaluation and model improvement. The current model is English-focused; unclear, very short or Arabic-language tickets should be reviewed manually. If the AI component fails, ticket creation can still continue with a default Medium priority and the failure is recorded for review.

*Appendix V screenshot reference: Figure 48 — AI severity panel with confidence, review notice and feedback controls.*

### 2.6 Resolve or reopen a ticket

When the issue has been addressed, IT Support should record the work performed and change the status to **Resolved**. A resolved ticket is closed to further comments and normal updates.

If the issue returns or the resolution was incomplete, IT Support can reopen the ticket and continue the work. Employees should not create repeated comments on a resolved request. They should contact IT Support and ask for the ticket to be reviewed.

## 3. Manual 2: System Administrator guide

This section is for users assigned the Administrator role. Administrator accounts can carry out IT Support tasks and have additional permissions for user administration and audit review. These permissions should only be used by authorised staff.

### 3.1 Re-authenticate before administration

1. Open **User Management** or **Audit Logs**. The system requests the administrator password before granting access to these sensitive pages.
2. Verify your identity. Enter the current administrator password and select **Verify and Continue**.
3. Complete the task promptly. Successful re-authentication remains valid for **five minutes**. After that period, the system asks for the password again. Some sensitive changes or exports may also request password confirmation.

Do not leave an authenticated administration page unattended. Sign out when administration is complete.

The login and administrator verification screens are shown in Appendix V Figure 43.

### 3.2 Create and maintain user accounts

1. Open **User Management**. After re-authentication, review the existing accounts and their assigned roles.
2. Create an account. Select **Add User**, enter the required account details and assign the role approved for that person. Check the username, email and role before saving.
3. Edit an account. Find the account using the search field, select **Edit** and change only the fields that need updating. Confirm the changes before leaving the page.
4. Reset a password. Select the password action for the correct user and follow the confirmation prompt. Communicate any temporary credentials only through an approved private channel; never place them in a ticket or audit note.
5. Enable or disable an account. Use the account status action when access must be granted or withdrawn. Deactivate accounts that no longer require access, following the organisation's approval process.

Assign the Employee role to ordinary requesters, IT Support to support staff, and Administrator only to people who need privileged user and audit functions. Avoid shared accounts because they weaken accountability in the audit trail.

*Appendix V screenshot reference: Figure 49 — User Management page with account actions and login lockouts.*

### 3.3 Review and clear login lockouts

1. Open the **Login Lockouts** area. It is shown below the user list on the User Management page.
2. Confirm the affected account. Check the account details and, where required, verify the user's identity through the organisation's normal process.
3. Lift the lockout. Use the **Lift Lockout** action only after confirming that the request is legitimate. Ask the user to try signing in again and investigate repeated lockouts rather than repeatedly clearing them without review.

Lifting a lockout does not reset the user's password. Use the password reset action separately when a password reset is actually required.

### 3.4 Review and export audit logs

1. Open **Audit Logs**. Re-authenticate when prompted. The page displays security-relevant activity, including the event time, user, action, details and source IP address.
2. Search or filter the records. Use the search field and category filter to review **Authentication**, **Tickets** or **Users** activity. Narrow the results to the event or account being investigated.
3. Export when necessary. Select **Export TXT** and complete any password confirmation requested by the application. Store the exported file in an approved protected location and share it only with authorised people.

Audit events are retained online for 90 days before being archived. Exported audit information can contain usernames, roles, IP addresses and operational details, so it must be handled as internal security information.

*Appendix V screenshot reference: Figure 50 — Audit Logs page with search, category filter and TXT export.*

## 4. Security and deployment notes

- The prototype currently uses HTTP rather than HTTPS. Use it only on the trusted test network for which it was configured. Do not expose it to the public internet or use it across an untrusted network until TLS is configured and verified.
- Use a separate named account for each administrator. Do not share credentials or leave privileged sessions open.
- Do not place passwords, authentication codes or unrelated personal information in tickets or attachments.
- The helpdesk is not an emergency response service. For smoke, electrical danger, injury or an active security incident, follow the organisation's immediate escalation procedure as well as recording the IT request.
- Automated email notifications and SLA timers are not part of the current prototype. Users should check the ticket dashboard for status changes.

## 5. Training and support checklist

Before handing the system to users, the administrator or trainer should:

- Provide each user with their own account and the correct role.
- Give Employees a short demonstration of submitting a ticket, tracking it and adding a comment.
- Give IT Support staff a demonstration of the queue, assignment controls, status changes and AI feedback panel.
- Give Administrators a separate demonstration of re-authentication, User Management, lockout review and audit-log export.
- Remind all users that AI severity is a recommendation and that safety/security concerns require human review.
- Explain that the test deployment uses HTTP and that users must follow the organisation's approved data-handling rules.
- Confirm how users should contact IT Support when their account is locked or a resolved issue returns.
