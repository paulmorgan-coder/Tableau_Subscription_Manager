# 📊 Tableau Subscription Manager

**Bulk manage subscriptions for Tableau Cloud and Tableau Server (On-Premise).**

This application bridges the gap in the native Tableau interface by allowing Administrators to perform "Many-to-Many" subscription creation (Many Users to Many Views) and bulk deletion in a single interface.

![Python](https://img.shields.io/badge/Python-3.8%2B-blue) ![Streamlit](https://img.shields.io/badge/Streamlit-1.28%2B-red)

## 🚀 Key Features

* **Universal Compatibility:** Works with both **Tableau Cloud** and **Tableau Server**.
* **Secure Authentication:** Supports **Personal Access Tokens (PAT)** to bypass MFA.
* **Bulk Creation:**
    * Select a Schedule.
    * Select a Workbook and specific Views.
    * Select multiple Users.
    * Generate subscriptions for all combinations in one click.
* **Audit & Delete:** View a master list of subscriptions and bulk delete via checkboxes.

## 📦 Installation

1.  **Clone the Repository**
    ```bash
    git clone [https://github.com/yourusername/tableau-subscription-manager.git](https://github.com/yourusername/tableau-subscription-manager.git)
    cd tableau-subscription-manager
    ```

2.  **Install Dependencies**
    ```bash
    pip install streamlit tableauserverclient pandas
    ```

## 🖥️ Usage

1.  **Run the Application**
    ```bash
    streamlit run app.py
    ```

2.  **Authentication (Sidebar)**
    * **Server URL:** Enter the full URL (e.g., `https://prod-useast-b.online.tableau.com`).
    * **Site Name:** The text in your URL after `/site/` (e.g., `marketing`). Leave blank for Default site.
    * **Auth Method:** Use Personal Access Token (PAT) if your server uses MFA.

3.  **Manage Subscriptions**
    * **Create:** Use Tab 1 to select Schedule -> Workbook -> Views -> Users.
    * **Delete:** Use Tab 2 to view all subscriptions, tick the boxes, and delete.

## ⚠️ Notes

* **Schedules:** On Tableau Cloud, you cannot create new schedules via API, only assign existing ones.
* **Permissions:** You must be a Site Administrator to manage subscriptions for other users.
