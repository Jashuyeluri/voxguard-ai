# Update your GitHub repository

1. Download and extract the updated project ZIP.
2. Open your existing local `voxguard-ai` Git repository folder. Copy the extracted project's files and folders into this folder and allow file replacements. Keep the existing hidden `.git` folder so Git retains the connection to GitHub.
3. Delete the old `dashboard.py` file if it remains. The new project removes Streamlit.
4. Open PowerShell in the existing repository folder and run:

   ```powershell
   git add -A
   git commit -m "Replace Streamlit dashboard with React"
   git push origin main
   ```

5. Render should deploy the new commit automatically if auto-deploy is enabled. In the existing API service's **Environment** settings, add `DASHBOARD_USERNAME`, `DASHBOARD_PASSWORD`, `SESSION_SECRET`, and `SESSION_COOKIE_SECURE=true`, then redeploy. Keep the existing `VOXGUARD_API_KEY`. Never put these values in GitHub.

The React dashboard and API now share one service URL. Sign in at the service's root URL after the redeploy completes.
