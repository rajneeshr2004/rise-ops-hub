

\# RISE Student–Mentor Operations Hub



An independent portfolio prototype demonstrating how software and workflow automation can streamline student enquiries, research applications, mentor allocation and onboarding.



\## Live Demo



\- Student Portal: https://rise-ops-hub-ezor.vercel.app/

\- Admin Dashboard: https://rise-ops-hub-ezor.vercel.app/admin

\- Backend Health: https://rise-ops-hub-api.onrender.com/health



This is an independent portfolio prototype, not an official RISE production system. All demonstration records should be synthetic.



\## Key Features



\- Public student enquiry and application portal

\- Automated lead capture using n8n

\- Centralised lead CRM

\- Application review and status management

\- Mentor directory and matching recommendations

\- Enrolment and onboarding task management

\- Simulated payment event processing

\- Protected administrator dashboard

\- Workflow monitoring and audit records

\- Separate administrator and guardian email notifications



\## Architecture



```mermaid

flowchart TD

&#x20;   S\[Student] --> V\[Vercel React Frontend]

&#x20;   A\[Administrator] --> V

&#x20;   V --> N\[n8n Lead Capture]

&#x20;   N --> B\[FastAPI Backend - Render]

&#x20;   V --> B

&#x20;   B --> D\[(Neon PostgreSQL)]

&#x20;   B --> W\[n8n Application Notification]

&#x20;   W --> M1\[Administrator Email]

&#x20;   W --> M2\[Guardian Confirmation]

```



\## Student Application Workflow



1\. Student submits a public enquiry.

2\. n8n sends the enquiry to FastAPI.

3\. FastAPI creates a lead in PostgreSQL.

4\. Student is redirected to the detailed application.

5\. Guardian email is checked against the original lead.

6\. Application is saved and linked to the lead.

7\. Separate notifications are sent to the administrator and guardian.



\## Technology Stack



| Layer | Technology |

|---|---|

| Frontend | React, Vite, CSS |

| Backend | Python, FastAPI |

| Database | PostgreSQL, Neon |

| ORM | SQLAlchemy |

| Automation | n8n |

| Frontend Hosting | Vercel |

| Backend Hosting | Render |

| Testing | Pytest |



\## Testing



The backend test suite passed 14 tests in the latest recorded verification.



The frontend production build was also verified successfully.



\## Local Setup



\### Backend



```powershell

python -m venv .venv

.\\.venv\\Scripts\\Activate.ps1

pip install -r backend/requirements.txt

python -m uvicorn app.main:app --app-dir backend --reload --env-file .env

```



\### Frontend



```powershell

cd frontend

npm install

npm run dev

```



Create a local `.env` file using `.env.example` as a reference. Never commit passwords, tokens or database credentials.



\## Reliability and Security



\- Signed, expiring administrator authentication tokens

\- Guardian email verification

\- Webhook retry handling

\- Audit logging and workflow monitoring

\- Local databases and environment secrets excluded from Git



\## Deployment Limitations



\- Render free instances can sleep after inactivity.

\- n8n currently runs locally and is exposed using a temporary Cloudflare Quick Tunnel.

\- The tunnel requires the local computer to remain running and its URL can change.

\- Payment processing is simulated; no live payment gateway is integrated.

\- Workflow monitoring uses stored application audit and payment events, not complete native n8n execution logs.



\## Repository Structure



```text

rise-ops-hub/

├── backend/

│   ├── app/

│   │   └── routes/

│   ├── tests/

│   └── requirements.txt

├── frontend/

│   ├── public/

│   ├── src/

│   └── package.json

├── automation/

├── docs/

├── .env.example

├── .gitignore

└── README.md

```



\## Project Objective



Demonstrate practical software development, workflow automation, database integration, API development, operational process design and reliability testing through a business operations use case.

## Project Screenshots

### 1. Public Student Portal
![Public student portal](docs/screenshots/01-public-portal.png)

### 2. Administrator Dashboard
![Administrator dashboard](docs/screenshots/02-admin-dashboard.png)

### 3. Application Management
![Application management](docs/screenshots/03-applications.png)

### 4. Automated Lead Capture
![Lead capture automation](docs/screenshots/04-automation-workflow.png)

### 5. Additional Automation View
![Additional automation workflow](docs/screenshots/05-automation-workflow.png)
