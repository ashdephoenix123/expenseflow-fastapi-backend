import secrets

from fastapi.responses import HTMLResponse


def email_page(action: str) -> HTMLResponse:
    nonce = secrets.token_urlsafe(24)
    verify = action == "verify"
    title = "Verify your email" if verify else "Reset your password"
    description = (
        "Confirm the password you chose when creating your account. Only continue if you signed up yourself."
        if verify else "Choose a new password for your ExpenseFlow account."
    )
    label = "Signup password" if verify else "New password"
    autocomplete = "current-password" if verify else "new-password"
    confirmation = "" if verify else '''
        <label for="confirm">Confirm new password</label>
        <input id="confirm" type="password" autocomplete="new-password" minlength="8" maxlength="128" required>
    '''
    button = "Verify email" if verify else "Reset password"
    success = "Email verified. You can now log in to ExpenseFlow." if verify else "Password reset. You can now log in to ExpenseFlow with your new password."
    mode = "true" if verify else "false"
    page = f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="referrer" content="no-referrer">
  <title>{title} | ExpenseFlow</title>
  <style nonce="{nonce}">
    * {{ box-sizing: border-box; }}
    body {{ font: 16px/1.5 system-ui, sans-serif; color: #17221e; background: #f3f6f4; margin: 0; min-height: 100vh; display: grid; place-items: center; padding: 24px; }}
    main {{ width: min(100%, 420px); background: white; border: 1px solid #dae3df; padding: 32px; border-radius: 16px; }}
    .brand {{ color: #21634e; font-weight: 750; margin: 0 0 24px; }}
    h1 {{ font-size: 27px; line-height: 1.2; margin: 0 0 12px; }}
    p {{ color: #4e5e56; }}
    label {{ display: block; font-weight: 600; margin: 16px 0 6px; }}
    input, button {{ width: 100%; font: inherit; padding: 11px; border-radius: 8px; }}
    input {{ border: 1px solid #9caea5; }}
    button {{ border: 0; margin-top: 20px; color: white; background: #21634e; font-weight: 650; cursor: pointer; }}
    button:disabled {{ opacity: .55; cursor: default; }}
    #status {{ margin-bottom: 0; }}
    #status.error {{ color: #a22626; }}
  </style>
</head>
<body>
  <main>
    <p class="brand">ExpenseFlow</p>
    <h1>{title}</h1>
    <p>{description}</p>
    <form id="action-form" method="post" hidden>
      <label for="password">{label}</label>
      <input id="password" type="password" autocomplete="{autocomplete}" minlength="8" maxlength="128" required>
      {confirmation}
      <button id="submit" type="submit">{button}</button>
    </form>
    <p id="status" role="status" aria-live="polite"></p>
    <noscript>Enable JavaScript and reopen the link from your email.</noscript>
  </main>
  <script nonce="{nonce}">
    const verify = {mode};
    let token = new URLSearchParams(location.hash.slice(1)).get('token');
    history.replaceState(null, '', location.pathname);
    const form = document.getElementById('action-form');
    const status = document.getElementById('status');
    const button = document.getElementById('submit');
    const password = document.getElementById('password');
    function show(message, error = false) {{
      status.textContent = message;
      status.className = error ? 'error' : '';
    }}
    if (!token || !/^[A-Za-z0-9_-]{{43}}$/.test(token)) {{
      show('This link is missing or invalid. Reopen the latest email or request a new link in ExpenseFlow.', true);
    }} else {{
      form.hidden = false;
      form.addEventListener('submit', async (event) => {{
        event.preventDefault();
        if (!verify && password.value !== document.getElementById('confirm').value) {{
          show('The passwords do not match.', true);
          return;
        }}
        button.disabled = true;
        show('Please wait…');
        try {{
          const body = verify ? {{ token, password: password.value }} : {{ token, new_password: password.value }};
          const response = await fetch(location.pathname, {{
            method: 'POST', headers: {{ 'Content-Type': 'application/json' }},
            credentials: 'omit', cache: 'no-store', body: JSON.stringify(body)
          }});
          if (response.ok) {{
            form.reset(); form.hidden = true; token = null;
            show('{success}');
          }} else {{
            const error = await response.json().catch(() => ({{}}));
            show(response.status === 400 && typeof error.detail === 'string' ? error.detail : 'Unable to continue right now. Please try again.', true);
          }}
        }} catch {{
          show('Unable to connect. Please try again.', true);
        }} finally {{
          button.disabled = false;
        }}
      }});
    }}
  </script>
</body>
</html>'''
    return HTMLResponse(page, headers={
        "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": (
            "default-src 'none'; "
            f"script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; "
            "connect-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'"
        ),
    })
