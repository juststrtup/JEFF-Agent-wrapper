# Jeff Pro V2 WordPress Plugin

`jeff-pro-v2/` contains the V2 plugin used on `/jeff-pro/`, including its PHP entry point, HTML template, CSS, JavaScript, and WebP assets. It registers `[jeff_pro_v2]`. WordPress deployment remains separate from Render deployment.

## Run Locally

1. Use a local WordPress installation and copy `jeff-pro-v2/` into `wp-content/plugins/`. Activate **Jeff Pro V2** under **Plugins**.
2. Configure a development signing secret in the WordPress server environment. Load it in the local site's `wp-config.php`, before WordPress is loaded:

   ```php
   define( 'JEFF_JWT_SECRET', getenv( 'JEFF_JWT_SECRET' ) );
   ```

   Set the backend's `WP_JWT_SECRET` to the same development value and `REQUIRE_AUTH=true`. Keep secret values, API keys, database credentials, and `wp-config.php` outside this repository.
3. Prepare the backend's Python environment, dependencies, local PostgreSQL database, and model settings as described in the [main README](../README.md). With the Python environment active and backend configuration loaded, run from the repository root:

   ```bash
   npm ci
   npm run build
   PORT=8010 bash start.sh
   ```

   The launcher applies Alembic migrations to the configured database; use a local development database.
4. In the **local WordPress copy** of `jeff-pro-v2.php`, set `API_BASE_URL` to `http://localhost:8010`. Include the local WordPress origin in the backend's `CORS_ORIGINS`. Keep the production URL in the repository copy.
5. Create a WordPress page containing `[jeff_pro_v2]` in a Shortcode block, or an Elementor Shortcode widget. Open it while logged in as an Administrator. To exercise membership gating, reproduce the site's `investor` role and Paid Memberships Pro membership setup locally.

Check streaming, mode history, quota, stats, and avatar assets. Logged-out visitors should see the login prompt; ordinary free accounts should see the upgrade prompt. Browser access to jsDelivr is required for Markdown rendering and DOCX uploads. When packaging for WordPress, ZIP the `jeff-pro-v2/` folder itself.
