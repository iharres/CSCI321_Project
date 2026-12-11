# Brick Wallet + BrickIntel AI

Project report and local installation guide | CSCI 321 semester project

Brick Wallet is a LEGO collection and investment tracking website. It lets users record their sets, view estimated resale values, track gains and losses, and research historical market transactions. BrickIntel AI v2.4 is a companion research assistant that uses a locally hosted large language model, retrieved LEGO information, and programmed financial tools to answer questions about a collection.

**Repository:** https://github.com/iharres/CSCI321_Project  
**Full-feature branch:** `frontend-template-redesign`. The `main` branch is an earlier version without the Marketplace and email verification features. Follow the clone command in Section 4.  
**Team:** Ian Harres — Backend; Immanuel Pitts — GitHub and Website Design; Will Stallworth — Frontend.

## 1. Project overview

The project addresses the difficulty of manually tracking LEGO purchase costs and secondary-market values. Instead of maintaining a spreadsheet and looking up every set separately, users can build a personal collection in Brick Wallet and use BrickIntel to interpret the information.

### Brick Wallet website

- Registration, email verification, login and logout.
- Individual portfolios stored in PostgreSQL.
- Manual set entry and Gemini-assisted LEGO box scanning.
- Condition-aware BrickLink resale estimates, outlier filtering and daily price caching.
- Portfolio cost, estimated market value, unrealized gains and return on cost.
- Portfolio and individual-set history, purchase-date editing and removal of holdings.
- Marketplace research page with condition filters, charts and recent transactions.

### BrickIntel AI assistant

- Separate sign-in using Brick Wallet credentials, or sample portfolio mode.
- Natural-language portfolio analysis, strongest and weakest holdings, and concentration by theme.
- Local LEGO catalog retrieval by set number, name or theme.
- BrickLink market statistics and historical sale summaries through the Java API.
- Selling scenarios with fees and shipping using programmed arithmetic.
- Reconstructed portfolio history, experimental investment score and expandable execution evidence.
- Qwen3 4B Instruct via Ollama, retrieval-augmented generation (RAG) and tool calling.

Marketplace is a research page, not a checkout or trading service. Pricing uses BrickLink sold-price data, not a combined eBay/BrickLink pricing engine. Portfolio history reconstructs the value of current holdings and excludes removed sets. The investment score is experimental, not a validated return forecast.

## 2. Architecture and repository layout

The browser sends requests to a Java Spring Boot REST API. Spring Security manages account sessions, and PostgreSQL stores user records and holdings. The Java backend obtains sales data from BrickLink, uses Gemini for box recognition, and sends account verification emails through Gmail SMTP. BrickIntel runs as a separate local Python HTTP server. It retrieves account and market data through Java, searches its small local catalog, executes approved financial tools, and communicates with Ollama to generate responses.

~~~text
Brick Wallet browser (5500)      BrickIntel browser (8766)
          |                               |
          |                        Python app.py
          |                         |     |     |
          |                         |  Catalog  Ollama (11434)
          |                         |  + tools  Qwen3 4B
          v                         v
           Java Spring Boot REST API (8080)
                |       |       |       |
            PostgreSQL BrickLink Gemini Gmail SMTP
              (5432)
~~~

~~~text
CSCI321_Project/
  README.md
  backend/                    Java Spring Boot application
    pom.xml                   Maven dependencies and Java version
    mvnw / mvnw.cmd           Maven Wrapper (macOS/Linux / Windows)
    src/main/java/...         Controllers, services, JPA entities
    src/main/resources/application.properties
  frontend/                   Static website (HTML, CSS, JavaScript)
    index.html                Collection dashboard
    script.js                 Login and portfolio behavior
    marketplace.html          Market research page
    marketplace.js            Sales charts and scoring
  brickintel/                 Local AI research assistant
    app.py                    HTTP server and LLM orchestration
    index.html                Chat interface
    Modelfile                 Custom Ollama model instructions
    lego_database.json        Small curated knowledge catalog
    portfolio.json            Illustrative demo portfolio
    retrieval.py              Weighted keyword retrieval
    analytics.py              Portfolio and selling calculations
    market_data.py            Market-data parsing
    investment_score.py       Experimental scoring rubric
    tools.py                  Approved tool registry
    account_data.py           Backend account integration
    session_data.py           Session management
    test_*.py                 Automated tests
~~~

## 3. Prerequisites

Install these before running the full platform. All components should run on the same computer for the default local configuration.

| Requirement | Purpose |
|---|---|
| [Git](https://git-scm.com/downloads) | Clone the repository |
| [JDK 25](https://adoptium.net/) | Required by the backend Maven configuration |
| [PostgreSQL](https://www.postgresql.org/download/) | Local database, normally on port 5432 |
| [Python](https://www.python.org/downloads/) 3.9+ | Static frontend server and BrickIntel; 3.11+ recommended |
| [Ollama](https://ollama.com/download) | Runs the local Qwen3 model |
| Modern browser | Opens both applications; Chart.js is loaded from a CDN |
| Internet and external credentials | Initial dependency/model downloads, BrickLink, Gemini and SMTP |

A separate Maven installation is not normally needed: the repository includes the Maven Wrapper. Allow several GB of free disk space for the model and dependencies. A computer with 16 GB RAM is a practical recommendation, not a tested minimum. Use installers appropriate for your OS and processor.

Check your installations:

~~~bash
git --version
java -version
python3 --version
psql --version
ollama --version
~~~

On Windows, use PowerShell and `py --version` in place of `python3 --version` (or use `python` if that is how Python was installed). If a command is missing, add the installation to PATH and reopen the terminal. Set JAVA_HOME to JDK 25 if Maven selects a different Java version.

## 4. Download the project

Open Terminal (macOS/Linux) or PowerShell (Windows). Navigate to the folder where you want to keep the project and run:

~~~bash
git clone --branch frontend-template-redesign https://github.com/iharres/CSCI321_Project.git
cd CSCI321_Project
git branch --show-current
~~~

The last command should print `frontend-template-redesign`. If the repository is inaccessible, ask the owner for access. You should see the backend, frontend and brickintel directories. Commands below start from the repository root unless otherwise noted. When opening a new terminal, first navigate back to that root using its actual path on your computer.

**AI-only shortcut:** To run BrickIntel with the sample portfolio, skip Sections 5–8 and go to Section 9. You do not need Java, PostgreSQL, BrickLink, Gemini or Gmail for local sample-mode questions. Live market data and real account access require the backend.

## 5. Set up PostgreSQL

Install and start PostgreSQL using the installer or package manager for your operating system. Check the local service:

~~~bash
pg_isready
~~~

The output should indicate that PostgreSQL is accepting connections. If not, start the database service first. Open psql as your local administrator (often postgres):

~~~bash
psql -h localhost -p 5432 -U postgres -d postgres
~~~

On macOS, especially with Homebrew, the postgres role may not exist. Try this instead, using your local administrative role:

~~~bash
psql -d postgres
~~~

Linux installations may use `sudo -u postgres psql` instead. On Windows you may use the SQL Shell or pgAdmin.

At the psql prompt, enter the following commands one at a time:

~~~sql
CREATE ROLE brickwallet LOGIN;
\password brickwallet
CREATE DATABASE lego_portfolio OWNER brickwallet;
\q
~~~

When prompted by the password command, choose a strong database password and enter it twice. If the role or database already exists, use an existing dedicated database or choose a different name and update the environment variables in Section 6. Do not delete an existing database to install the project. For a clean test alongside an existing installation, use a separate database and role.

Verify that you can connect:

~~~bash
psql -h localhost -p 5432 -U brickwallet -d lego_portfolio
~~~

Enter the password you just created and type `\q` to exit. Spring Boot uses JPA/Hibernate with ddl-auto=update to create or update tables on startup. A fresh database does not require a separate SQL import. The role must have permission to create tables in the database schema.

Use your own database settings through the environment variables below; do not rely on any development credentials in the repository configuration. Any real credentials previously committed should be rotated.

## 6. Configure external services and credentials

The Java backend initializes BrickLink and Gemini clients at startup. Provide all four BrickLink credentials and a Gemini key even if you intend to enter sets manually. Gmail credentials are needed to register and verify new accounts.

| Service | Required environment variables | Where to obtain them |
|---|---|---|
| PostgreSQL | SPRING_DATASOURCE_URL, SPRING_DATASOURCE_USERNAME, SPRING_DATASOURCE_PASSWORD | Your database from Section 5 |
| BrickLink | BRICKLINK_CONSUMER_KEY, BRICKLINK_CONSUMER_SECRET, BRICKLINK_TOKEN, BRICKLINK_TOKEN_SECRET | [BrickLink API portal](https://www.bricklink.com/v3/api.page) |
| Gemini | GEMINI_API_KEY | [Google AI Studio](https://aistudio.google.com/apikey) |
| Gmail SMTP | MAIL_USERNAME, MAIL_PASSWORD | Gmail sender address and Google app password |
| Verification URL (optional) | BRICKWALLET_BACKEND_URL | Defaults to http://localhost:8080 |

### BrickLink

Sign in to BrickLink and obtain the consumer key, consumer secret, token and token secret through its API portal. Follow the API registration and IP authorization requirements. These are four different credentials, not your ordinary BrickLink login password. See the [BrickLink API documentation](https://static.bricklink.com/alpha/default/api_wiki.html).

### Gemini

Create an API key in Google AI Studio with appropriate Gemini API access. The current Java service requests `gemini-3.6-flash` for image identification. Model availability, quota and billing depend on the account. If image recognition reports a model-access error, consult the [Gemini model documentation](https://ai.google.dev/gemini-api/docs/models). Manual entry does not call Gemini for recognition, but the backend still needs a nonempty key to initialize.

### Gmail verification

Use a dedicated sender account if possible. Enable [Google 2-Step Verification](https://myaccount.google.com/security) and generate an [app password](https://myaccount.google.com/apppasswords) if your account is eligible.

- MAIL_USERNAME is the complete Gmail address sending the verification messages (for example, sender@example.com is a placeholder, not a value to use).
- MAIL_PASSWORD is the 16-character Google app password, not the regular Gmail password or a six-digit sign-in verification code. Remove the spaces Google displays between groups of characters.
- Generate the app password using the same Google account as MAIL_USERNAME.
- The email entered on Brick Wallet's registration form is the recipient, not necessarily the sender.

SMTP uses smtp.gmail.com on port 587 with STARTTLS. If app passwords are unavailable, a compatible SMTP provider requires configuration changes. Registration requires configured mail credentials on this branch; an email delivery failure after account creation leaves that account unverified.

### Set environment variables (macOS/Linux)

Use one terminal for configuring credentials and launching Java. Macs commonly use Zsh by default. Enter Bash first:

~~~bash
bash
~~~

Run each command below **individually**, not as one pasted block. For each read prompt, enter only the corresponding value and press Enter once. Secret input will be invisible; wait for the normal shell prompt to return before running the next command. This avoids placing secret values in command history.

~~~bash
export SPRING_DATASOURCE_URL='jdbc:postgresql://localhost:5432/lego_portfolio'
export SPRING_DATASOURCE_USERNAME='brickwallet'
read -rsp 'Database password: ' SPRING_DATASOURCE_PASSWORD; echo
read -rsp 'BrickLink consumer key: ' BRICKLINK_CONSUMER_KEY; echo
read -rsp 'BrickLink consumer secret: ' BRICKLINK_CONSUMER_SECRET; echo
read -rsp 'BrickLink token: ' BRICKLINK_TOKEN; echo
read -rsp 'BrickLink token secret: ' BRICKLINK_TOKEN_SECRET; echo
read -rsp 'Gemini API key: ' GEMINI_API_KEY; echo
read -rp 'Gmail sender address: ' MAIL_USERNAME
read -rsp 'Gmail app password: ' MAIL_PASSWORD; echo
~~~

Replace the database name and role in the first two commands if you used different names in Section 5. When entering MAIL_USERNAME, supply your entire Gmail address only, with no quotes or extra text at the prompt. For MAIL_PASSWORD, paste the 16 characters once, without spaces or quotes.

After entering the values, export them:

~~~bash
export SPRING_DATASOURCE_PASSWORD BRICKLINK_CONSUMER_KEY BRICKLINK_CONSUMER_SECRET
export BRICKLINK_TOKEN BRICKLINK_TOKEN_SECRET GEMINI_API_KEY MAIL_USERNAME MAIL_PASSWORD
~~~

Check that all ten variables are populated without exposing their values:

~~~bash
for var in SPRING_DATASOURCE_URL SPRING_DATASOURCE_USERNAME SPRING_DATASOURCE_PASSWORD BRICKLINK_CONSUMER_KEY BRICKLINK_CONSUMER_SECRET BRICKLINK_TOKEN BRICKLINK_TOKEN_SECRET GEMINI_API_KEY MAIL_USERNAME MAIL_PASSWORD; do
    if printenv "$var" | grep -q .; then
        echo "$var: OK"
    else
        echo "$var: MISSING"
    fi
done
~~~

Check the Gmail app password length without printing it:

~~~bash
echo ${#MAIL_PASSWORD}
~~~

It should print 16. If it prints 0 or a different length, run the MAIL_PASSWORD read command again, paste only the app password and export MAIL_PASSWORD again. Verify the sender address privately; do not share it or your credentials in screenshots. These checks verify presence and length, not whether external services accept the credentials.

### Set environment variables (Windows PowerShell)

Run this helper in the same PowerShell window you will use to launch Java. Set the values one at a time when prompted.

~~~powershell
$env:SPRING_DATASOURCE_URL = 'jdbc:postgresql://localhost:5432/lego_portfolio'
$env:SPRING_DATASOURCE_USERNAME = 'brickwallet'
function Set-LocalSecret($name) {
    $secret = Read-Host $name -AsSecureString
    $value = (New-Object System.Net.NetworkCredential('', $secret)).Password
    [Environment]::SetEnvironmentVariable($name, $value, 'Process')
}
Set-LocalSecret SPRING_DATASOURCE_PASSWORD
Set-LocalSecret BRICKLINK_CONSUMER_KEY
Set-LocalSecret BRICKLINK_CONSUMER_SECRET
Set-LocalSecret BRICKLINK_TOKEN
Set-LocalSecret BRICKLINK_TOKEN_SECRET
Set-LocalSecret GEMINI_API_KEY
$env:MAIL_USERNAME = Read-Host 'Gmail sender address'
Set-LocalSecret MAIL_PASSWORD
$env:MAIL_PASSWORD.Length
~~~

The last command should return 16.

For both operating systems, variables are temporary and must be configured again after closing the terminal. Keep the backend terminal open. Environment variables do not automatically transfer to an already-running IDE or another terminal. Never commit API keys, database passwords or Gmail app passwords.

## 7. Launch the Java backend (Terminal 1)

In the same terminal where the credentials were configured, start from the repository root.

macOS/Linux:

~~~bash
cd backend
chmod +x mvnw
./mvnw spring-boot:run
~~~

Windows PowerShell:

~~~powershell
cd backend
.\mvnw.cmd spring-boot:run
~~~

The first run downloads Maven dependencies. Wait for Spring Boot to start and report its embedded server running on port 8080. Leave this terminal running.

Open http://localhost:8080/api/csrf in a browser. A successful JSON response contains a token and headerName. Do not share the token. A market-data test is http://localhost:8080/api/bricklink/price/10294?condition=NEW, which should return BrickLink-derived JSON if the upstream service and credentials work. The backend root is not the website.

If port 8080 is already in use, stop the older backend before starting a new instance. When updating credentials, stop the backend with Ctrl+C, set the variables in that same shell and restart it.

## 8. Launch and use Brick Wallet (Terminal 2)

Open a new terminal and navigate to the repository root. The frontend server must run **inside the frontend directory**, not the root of the repository.

macOS/Linux:

~~~bash
cd frontend
pwd
ls
python3 -m http.server 5500 --bind 127.0.0.1
~~~

Windows PowerShell:

~~~powershell
cd frontend
Get-Location
Get-ChildItem
py -m http.server 5500 --bind 127.0.0.1
~~~

The directory listing should include index.html, script.js, style.css and marketplace.html.

Open http://localhost:5500/index.html. Use localhost consistently for the website and backend to avoid confusing browser sessions. Do not open index.html directly as a file. No npm installation or frontend build is required. Chart.js needs internet access to load from its CDN. If the browser shows a directory listing of backend, frontend and brickintel, stop the static server with Ctrl+C and restart it in frontend.

### Create your first account and add a set

1. Open the login/registration form. Enter a new username, an email address you control, a password of at least eight characters, and matching confirmation.
2. Click Register. Check your inbox and spam folder for the message titled "Verify your Brick Wallet account."
3. Open the verification link in a browser on the same computer running Java. Click Verify email address on the confirmation page. The link is single-use and expires after 24 hours.
4. Return to the website and log in with your username and Brick Wallet password. A second account with the same normalized email is rejected. Older legacy accounts without an email are exempt from verification.
5. Under Add a Set, enter a set number (for example, 10294), your purchase price, purchase date and condition (new or used). Click Add Set. Alternatively, upload a box photograph and use Scan Set Number, then verify the recognized number before saving.
6. Review the portfolio summary, top holdings, individual cards and history charts. Update missing purchase dates when necessary. Removing a holding removes it from the current portfolio and reconstructed history; this does not record a sale.
7. Open Marketplace. Research a set number, change the condition and chart period, and inspect recent sales and the experimental score. Add to collection prefills the form; it does not buy or automatically save a set.

If email delivery fails, wait at least 60 seconds before clicking Resend verification. Enter your original registered username and Brick Wallet account password. Resend always uses the email address stored when that account was first registered. It does not change the recipient to an address newly typed into the form. Use a new username and an unused email you control to test registration at another address.

## 9. Launch BrickIntel AI (Terminals 3 and 4)

BrickIntel can run independently in sample mode or alongside the website. The Python code uses the standard library, so no pip requirements file or additional Python packages are needed. The custom model uses existing Qwen3 weights with project-specific instructions; it was not trained or fine-tuned from scratch.

### Start Ollama (Terminal 3)

Open the installed Ollama application. If the server is not already running, start it in its own terminal:

~~~bash
ollama serve
~~~

Leave it running. If the address is already in use, Ollama may already be running; check ollama list in another terminal. Its local API normally uses port 11434.

### Download and create the model, then launch BrickIntel (Terminal 4)

Open a new terminal and navigate to the repository root.

~~~bash
cd brickintel
ollama pull qwen3:4b-instruct
ollama create brickintel-v2 -f Modelfile
ollama list
python3 app.py
~~~

On Windows, use `py app.py` for the last command. The first model download may take several GB. ollama list should include brickintel-v2:latest. The Modelfile sets a low temperature, a 4096-token context and project-specific instructions. See the [Ollama model listing](https://ollama.com/library/qwen3%3A4b-instruct).

Open http://127.0.0.1:8766/ manually or click BrickIntel AI in Brick Wallet. This is a separate local application. The navigation link does not start the Python server automatically. Keep app.py and Ollama running. You do not need to pull the base model and recreate the custom model every time you start the app unless you change the model or Modelfile.

### Try sample mode first

Select the demo portfolio. The sample has $1,750 cost, $2,100 estimated value, $350 gain and 20% return. These are illustrative amounts, not live prices.

| Example prompt | Expected behavior |
|---|---|
| Analyze my portfolio and biggest concentration risk. | Summarizes sample holdings; Icons represents about 46.67% of the value. |
| If I sell everything with a 12% fee and $40 shipping, what is my profit? | $58 before tax for the sample portfolio. |
| Compare Titanic and Millennium Falcon using the catalog. | Retrieves catalog information without inventing market prices. |
| Get the BrickLink price for 10294. | Requires Java and valid external credentials; returns market data or explicit unavailability. |
| Calculate the BrickIntel investment score for Titanic 10294. | Requires enough valid dated sales; returns the experimental score or reports insufficient data. |

Expand Evidence & tool execution to inspect the retrieved data and functions actually used. Some numerical requests are answered with deterministic tools rather than asking the LLM to reproduce the numbers.

### Connect a real Brick Wallet account

With Java and PostgreSQL running, sign in inside BrickIntel using the same verified username and password you used on Brick Wallet. The chatbot has its own session and does not automatically inherit the website login. Click Refresh after changing holdings in Brick Wallet or ask a question to retrieve the current account snapshot.

Try "Analyze my portfolio" and "Show my portfolio history over 6 months." Sign out or switch to demo mode to return to the sample portfolio. BrickIntel does not change holdings, execute trades or send passwords to Ollama. Market values can be cached or unavailable, and the experimental score is not a guarantee of future returns.

## 10. Quick reference: running services

| Component | Address | Startup command from the appropriate directory |
|---|---|---|
| PostgreSQL | localhost:5432 | Start the installed service |
| Java API | http://localhost:8080 | From backend: `./mvnw spring-boot:run` (Windows: `.\mvnw.cmd spring-boot:run`) |
| Brick Wallet | http://localhost:5500/index.html | From frontend: `python3 -m http.server 5500 --bind 127.0.0.1` |
| Ollama | http://127.0.0.1:11434 | Open Ollama or `ollama serve` |
| BrickIntel AI | http://127.0.0.1:8766/ | From brickintel: `python3 app.py` |

Use separate terminal windows for the backend, frontend, Ollama (if needed) and BrickIntel. On Windows use py in place of python3. Stop terminal-based applications with Ctrl+C. For future sessions, start the database, configure credentials again, launch Java and the frontend, ensure Ollama is running, and start BrickIntel. There is no need to clone the project, recreate the database or reinstall the model every time.

## 11. Testing and troubleshooting

### Automated tests

From the brickintel directory:

~~~bash
python3 -m unittest -v test_brickintel test_investment_score test_account test_session
~~~

On Windows use py instead of python3. All 32 tests passed during preparation of the project documentation. These tests use controlled data and mocked integrations to check arithmetic, retrieval, scoring, route parsing, tool calls and account/session behavior. They do not by themselves establish live model inference or external API availability.

To run the Java tests, use `./mvnw test` from backend (Windows: `.\mvnw.cmd test`) with PostgreSQL and required credentials configured; the Spring context test initializes backend services.

### Manual installation test

On December 11, 2026, the project was installed from a fresh clone on macOS with a separate PostgreSQL database. The project author confirmed that the website and BrickIntel AI worked locally, after correcting Gmail sender and app-password input. The troubleshooting notes below reflect that installation. Windows and Linux commands are documented but have not been independently tested end to end. Live external API access depends on each user's credentials, network and service availability.

For a new installation:

- Verify the Java backend starts and the CSRF endpoint responds.
- Register, receive the verification email, confirm the address and log in.
- Confirm duplicate normalized email registration is rejected.
- Add a set, refresh the page and confirm the holding persists; load its history.
- Search Marketplace and change the condition and chart period.
- Run the BrickIntel sample scenario and inspect evidence.
- Sign in inside BrickIntel and verify account holdings match Brick Wallet.

### Common problems

| Symptom | Suggested fix |
|---|---|
| Maven reports an invalid Java release | Use JDK 25 and correct JAVA_HOME; check `./mvnw -v`. |
| PostgreSQL role postgres does not exist on a Mac | Try `psql -d postgres` as your local administrator. |
| Database connection refused or password rejected | Start PostgreSQL, verify port, role and database, and test with psql. |
| Shell says event not found | Enter Bash first. Use the individual read prompts in Section 6 rather than unquoted secret values. |
| Backend reports missing BrickLink or Gemini credentials | Export all required variables in the same terminal that starts Java. |
| Website shows a directory listing | Stop the frontend server and start it inside frontend, then open localhost:5500/index.html. |
| Security check failed / HTTP 403 | Use http://localhost:5500/index.html consistently, hard refresh (Cmd+Shift+R on Mac or Ctrl+Shift+R on Windows/Linux), or open a private browser window. Restarting Java may invalidate old sessions. Do not disable CSRF protection. |
| Email delivery failed / Could not parse mail | Check that MAIL_USERNAME is a complete, valid sender address without quotes or extra spaces. Check the stored registration email and ensure MAIL_PASSWORD is the correct 16-character app password. Stop Java, correct the variables and restart Java. |
| Verification email not received | Check inbox/spam and sender account, SMTP availability and app password. Wait 60 seconds, then resend with the registered username and account password. |
| Resend goes to another address | Resend uses the original email stored for the account; editing the email input does not change it. Register a new account with an unused address you control if needed. |
| Verification link fails | Open the email link on the same computer running Java; request a new link if expired or used. |
| Marketplace returns 404 | Confirm the full-feature branch and restart the correct backend and frontend. |
| Chart is blank | Check the date range, upstream sales records, Chart.js CDN and browser console. Missing sales are not zero prices. |
| Ollama connection error / model not found | Start Ollama, check ollama list, pull qwen3:4b-instruct and create brickintel-v2 from the brickintel directory. |
| BrickIntel cannot access account or market data | Start Java on port 8080, check credentials, verify the account and sign in inside BrickIntel. Sample mode remains available. |
| Score unavailable | Requires at least ten valid dated sales. Missing currency or condition information can make the score provisional. |
| Port already in use | Stop the previous server. The project uses fixed local API addresses, so changing ports may require matching configuration or code changes. |

If email delivery still fails, first distinguish an HTTP 403 security error from a successful registration response with emailSent=false. In the latter case, the account is pending verification and the mail sender failed. Correct configuration before retrying; do not repeatedly register the same account. For SMTP troubleshooting, verify TLS and account authentication without exposing secrets or disabling certificate validation.

Keep these servers local. This is an independent student project, not affiliated with the LEGO Group, and has not been hardened for public deployment. Do not distribute private API credentials or use any sample credentials for real accounts.

For more detail on the AI implementation, see [brickintel/README.md](brickintel/README.md).
