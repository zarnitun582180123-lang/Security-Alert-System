# 🛡️ Security Alert System

A lightweight, secure, and intuitive web-based **Security Alert & User Management System** built with **Python, Flask, and HTML/CSS**. This system provides an administrative dashboard to monitor security logs, manage user access, and track system alerts in real-time.

---

## ✨ Features

- **🛡️ Admin Dashboard**: Centralized panel to monitor active security status and manage system configurations.
- **👥 User Management**: Seamlessly add, update, and manage system users with secure routing.
- **📑 Real-time Security Logs**: Detailed tracking of access logs and security events for audit purposes.
- **🔐 Secure Authentication**: Integrated login system to prevent unauthorized access to the admin dashboard.
- **🎨 Responsive UI**: Modern, clean, and user-friendly web interface powered by custom templates.

---

## 🛠️ Tech Stack

- **Backend:** Python, Flask
- **Frontend:** HTML5, CSS3, Jinja2 Templates
- **Scripting:** Native Python security and administration logics

---

## 📂 Project Structure

```text
Security-Alert-System/
│
├── admin_dashboard.py    # Main Flask application with administrative routing
├── security.py           # Core security logic, scripting, and processing
├── templates/            # Frontend HTML templates
│   ├── index.html        # Main dashboard view
│   ├── login.html        # Secure admin login page
│   ├── logs.html         # Live security logs viewer
│   └── update_user.html  # User information modification interface
└── README.md             # Project documentation
