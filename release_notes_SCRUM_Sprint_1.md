## Highlights

### Create Transaction Summary Report

Transaction Summary Report
Project Overview
This feature enables financial administrators to generate and view transaction reports within Jira. It aims to streamline daily sales reconciliation by providing a high-level overview and a detailed breakdown of transaction data. 
Key Features
• Custom Filtering: Select specific date ranges (Start/End Date) via a date picker.
• Data Table: Displays critical metrics like Transaction ID, Amount, Status, and Customer ID.
• Revenue Totals: Automatically calculates and displays the sum of successful transactions at the bottom.
• Export Options: Supports downloading generated reports in CSV or XLS formats for offline analysis. 
Setup & Configuration
To ensure the report functions correctly, follow these steps:
1. Custom Fields: Verify the following fields are created and active in your project: Transaction ID, Amount, Status, and Transaction Date.
2. Permissions: Users must have "View Reports" and "Browse Projects" permissions to access the report dashboard.
3. Search Filter: Save a JQL filter (e.g., project = "TRANS" AND issuetype = "Transaction") to serve as the data source. 
Usage Guide
1. Navigate to the Reports section in your Jira sidebar.
2. Select Transaction Summary Report from the available custom reports.
3. Choose your desired Duration (Start/End date) and click Generate Report.
4. Use the Download icon at the top right to save the data as a CSV file. 
Documentation Best Practices
• Keep it Current: Update this file whenever you change report columns or logic.
• Visuals: Attach a screenshot or GIF of the final report dashboard to the README for quick reference.
• Ambiguity: Use precise language for field names to avoid confusion during technical reviews.

*QA Certified: Yes*


**Attachments**
- [SCRUM-1_delegatepass.pdf](./attachments/SCRUM-1_delegatepass.pdf)


## Key Updates

_See Highlights above for full details on each item._


## Bug Fixes

- Login button unresponsive on mobile [NEEDS REVIEW]