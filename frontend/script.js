console.log("Script is running");


// ======================================================
// API CONFIGURATION
// ======================================================

const API_HOST =
    window.location.hostname || "localhost";

const API_URL =
    `http://${API_HOST}:8080`;

console.log(
    "Backend API:",
    API_URL
);


// ======================================================
// CSRF SECURITY
// ======================================================

let csrfToken = null;
let csrfHeaderName = null;


/*
 * Get a CSRF token from Spring Security.
 */
async function refreshCsrfToken() {

    try {

        const response = await fetch(
            `${API_URL}/api/csrf`,
            {
                method: "GET",
                credentials: "include"
            }
        );


        if (!response.ok) {

            throw new Error(
                "Could not retrieve CSRF token"
            );
        }


        const csrf =
            await response.json();


        csrfToken =
            csrf.token;

        csrfHeaderName =
            csrf.headerName;


        console.log(
            "CSRF token loaded"
        );


        return true;


    } catch (error) {

        console.error(
            "CSRF error:",
            error
        );


        csrfToken = null;
        csrfHeaderName = null;


        return false;
    }

}


/*
 * Create headers containing the current CSRF token.
 */
function getCsrfHeaders() {

    if (!csrfToken || !csrfHeaderName) {

        return {};
    }


    return {
        [csrfHeaderName]: csrfToken
    };
}


// ======================================================
// LEGO BOX IMAGE SCANNER - GEMINI
// ======================================================

document
    .getElementById("scan-image-button")
    .addEventListener("click", async () => {

        const imageInput =
            document.getElementById("lego-image");

        const status =
            document.getElementById("scan-status");

        const setNumberInput =
            document.getElementById("set-number");


        if (!imageInput.files.length) {

            status.textContent =
                "Please select an image first.";

            return;
        }


        if (!csrfToken) {

            await refreshCsrfToken();
        }


        const image =
            imageInput.files[0];


        status.textContent =
            "Identifying LEGO set...";


        const formData =
            new FormData();

        formData.append(
            "image",
            image
        );


        try {

            const response = await fetch(
                `${API_URL}/api/scan-lego`,
                {
                    method: "POST",

                    credentials: "include",

                    headers: {
                        ...getCsrfHeaders()
                    },

                    body: formData
                }
            );


            if (!response.ok) {

                throw new Error(
                    "Could not identify LEGO set."
                );
            }


            const result =
                await response.json();


            console.log(
                "Gemini result:",
                result
            );


            if (!result.setNumber) {

                status.textContent =
                    "Could not identify the LEGO set.";

                return;
            }


            setNumberInput.value =
                result.setNumber;


            status.textContent =
                `Found: ${result.name} (${result.setNumber})`;


        } catch (error) {

            console.error(
                "Gemini scan error:",
                error
            );


            status.textContent =
                "Error identifying LEGO set.";
        }

    });


// ======================================================
// ACCOUNT ELEMENTS
// ======================================================

const loginButton =
    document.getElementById("login-button");

const loginDropdown =
    document.getElementById("login-dropdown");

const userArea =
    document.getElementById("user-area");

const usernameButton =
    document.getElementById("username-button");

const userDropdown =
    document.getElementById("user-dropdown");


// ======================================================
// REMOVE OLD LOCAL STORAGE LOGIN DATA
// ======================================================

localStorage.removeItem("userId");
localStorage.removeItem("username");


// ======================================================
// CHECK CURRENT LOGIN SESSION
// ======================================================

async function checkLogin() {

    try {

        const response = await fetch(
            `${API_URL}/api/session/me`,
            {
                method: "GET",
                credentials: "include"
            }
        );


        console.log(
            "/api/session/me status:",
            response.status
        );


        if (!response.ok) {

            loginButton.style.display =
                "block";

            loginDropdown.style.display =
                "none";

            userArea.style.display =
                "none";

            return false;
        }


        const user =
            await response.json();


        console.log(
            "Current logged-in user:",
            user
        );


        loginButton.style.display =
            "none";

        loginDropdown.style.display =
            "none";

        userArea.style.display =
            "block";

        usernameButton.textContent =
            user.username;


        return true;


    } catch (error) {

        console.error(
            "Could not check login session:",
            error
        );


        loginButton.style.display =
            "block";

        loginDropdown.style.display =
            "none";

        userArea.style.display =
            "none";


        return false;
    }

}


// ======================================================
// LOGIN DROPDOWN
// ======================================================

loginButton.addEventListener(
    "click",
    () => {

        if (
            loginDropdown.style.display === "none" ||
            loginDropdown.style.display === ""
        ) {

            loginDropdown.style.display =
                "block";

        } else {

            loginDropdown.style.display =
                "none";
        }

    }
);


// ======================================================
// USER DROPDOWN
// ======================================================

usernameButton.addEventListener(
    "click",
    () => {

        if (
            userDropdown.style.display === "none" ||
            userDropdown.style.display === ""
        ) {

            userDropdown.style.display =
                "block";

        } else {

            userDropdown.style.display =
                "none";
        }

    }
);


// ======================================================
// LOGIN
// ======================================================

document
    .getElementById("submit-login")
    .addEventListener("click", async () => {

        const username =
            document
                .getElementById("login-username")
                .value
                .trim();

        const password =
            document.getElementById(
                "login-password"
            ).value;

        const message =
            document.getElementById(
                "login-message"
            );


        if (!username || !password) {

            message.textContent =
                "Enter your username and password.";

            return;
        }


        if (!csrfToken) {

            const csrfLoaded =
                await refreshCsrfToken();


            if (!csrfLoaded) {

                message.textContent =
                    "Security initialization failed.";

                return;
            }
        }


        message.textContent =
            "Logging in...";


        try {

            const response = await fetch(
                `${API_URL}/api/session/login`,
                {
                    method: "POST",

                    credentials: "include",

                    headers: {
                        "Content-Type":
                            "application/json",

                        ...getCsrfHeaders()
                    },

                    body: JSON.stringify({
                        username: username,
                        password: password
                    })
                }
            );


            console.log(
                "Login response status:",
                response.status
            );


            if (!response.ok) {

                const details = await response.json().catch(() => ({}));
                throw new Error(response.status === 403 && details.message
                    ? details.message : "Invalid username or password");
            }


            const user =
                await response.json();


            console.log(
                "Login successful:",
                user
            );


            /*
             * Authentication changed.
             * Get a fresh CSRF token for
             * the authenticated session.
             */
            await refreshCsrfToken();


            const loggedIn =
                await checkLogin();


            if (!loggedIn) {

                throw new Error(
                    "Login succeeded, but the session could not be saved."
                );
            }


            message.textContent =
                "Login successful!";


            document.getElementById(
                "login-password"
            ).value = "";


            loginDropdown.style.display =
                "none";


            await loadPortfolio();

            // Load the selected portfolio history immediately after sign-in.
            const activePeriod = document.querySelector(".portfolio-period-button.active");
            await loadPortfolioHistory(activePeriod?.dataset.period || "6M");


        } catch (error) {

            console.error(
                "Login error:",
                error
            );


            message.textContent =
                error.message;
        }

    });


// ======================================================
// REGISTER
// ======================================================

async function submitRegistration(resend) {
    const username = document.getElementById("register-username").value.trim();
    const email = document.getElementById("register-email").value.trim();
    const password = document.getElementById("register-password").value;
    const confirm = document.getElementById("register-confirm").value;
    const message = document.getElementById("register-message");
    if (!username || !password || (!resend && (!email || password !== confirm || password.length < 8))) {
        message.textContent = resend ? "Enter your registered username and password." : "Enter a username, valid email, and matching passwords of at least 8 characters.";
        return;
    }
    const buttons = [document.getElementById("submit-register"), document.getElementById("resend-verification")];
    buttons.forEach(b => b.disabled = true);
    message.textContent = "Sending verification email...";
    try {
        if (!csrfToken && !await refreshCsrfToken()) throw Error("Security initialization failed.");
        const response = await fetch(API_URL + (resend ? "/api/resend-verification" : "/api/register"), {
            method:"POST", credentials:"include",
            headers:{"Content-Type":"application/json", ...getCsrfHeaders()},
            body:JSON.stringify(resend ? {username,password} : {username,email,password})
        });
        if (!response.ok) {
            const errors = {400:"Check your email, username, and password, or confirm the account still needs verification.",401:"Invalid username or password.",403:"Security check failed. Refresh and try again.",409:"Username or email already exists.",429:"Wait 60 seconds before requesting another verification email.",503:"Email sending is not configured on the backend."};
            throw Error(errors[response.status] || "Registration or email request failed.");
        }
        const result = await response.json();
        message.textContent = result.message || "Check your email.";
        if (result.emailSent) {
            document.getElementById("register-password").value = "";
            document.getElementById("register-confirm").value = "";
        }
    } catch(error) {
        message.textContent = error.message;
    } finally {
        buttons.forEach(b => b.disabled = false);
    }
}
document.getElementById("submit-register").addEventListener("click", () => submitRegistration(false));
document.getElementById("resend-verification").addEventListener("click", () => submitRegistration(true));


// ======================================================
// LOGOUT
// ======================================================

document
    .getElementById("logout-button")
    .addEventListener("click", async () => {

        try {

            if (!csrfToken) {

                await refreshCsrfToken();
            }


            const response = await fetch(
                `${API_URL}/api/session/logout`,
                {
                    method: "POST",

                    credentials: "include",

                    headers: {
                        ...getCsrfHeaders()
                    }
                }
            );


            console.log(
                "Logout status:",
                response.status
            );


            /*
             * Logout invalidates the authenticated
             * session, so obtain a fresh anonymous
             * CSRF token.
             */
            csrfToken = null;
            csrfHeaderName = null;

            await refreshCsrfToken();


        } catch (error) {

            console.error(
                "Logout error:",
                error
            );
        }


        userDropdown.style.display =
            "none";


        loginButton.style.display =
            "block";

        userArea.style.display =
            "none";


        location.reload();

    });


// ======================================================
// LOAD PORTFOLIO
// ======================================================

function localToday() {
    const d = new Date();
    return [d.getFullYear(),String(d.getMonth()+1).padStart(2,"0"),String(d.getDate()).padStart(2,"0")].join("-");
}
function activePortfolioPeriod() {
    return document.querySelector(".portfolio-period-button.active")?.dataset.period || "6M";
}
function walletMoney(value) {
    return typeof value === "number" && Number.isFinite(value)
        ? value.toLocaleString("en-US", {style:"currency",currency:"USD"})
        : "—";
}

function walletEscape(value) {
    return String(value ?? "").replace(/[&<>"']/g, c => ({
        "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
    }[c]));
}

function renderWalletSummary(portfolio) {
    document.getElementById("total-cost").textContent = "Cost: " + walletMoney(portfolio.totalCost);
    document.getElementById("current-value").textContent = walletMoney(portfolio.currentValue);
    document.getElementById("profit").textContent = walletMoney(portfolio.profit);
    document.getElementById("set-count").textContent = String(portfolio.sets.length);
    const rate = portfolio.totalCost > 0 ? 100 * portfolio.profit / portfolio.totalCost : null;
    document.getElementById("portfolio-return").textContent = Number.isFinite(rate)
        ? (rate >= 0 ? "+" : "") + rate.toFixed(2) + "% return on cost" : "Return unavailable (zero cost)";
    const top = document.getElementById("top-holdings");
    top.replaceChildren();
    const sorted = [...portfolio.sets].sort((a,b) => b.currentValue - a.currentValue).slice(0,4);
    if (!sorted.length) {
        const p = document.createElement("p");
        p.className = "wallet-empty";
        p.textContent = "No holdings yet.";
        top.append(p);
    }
    sorted.forEach((set, i) => {
        const sealed = set.condition === "NEW" || set.condition === "N";
        const color = ["red","blue","green","yellow"][i];
        const row = document.createElement("div");
        row.className = "row";
        row.innerHTML = `<div class="set-name"><span class="swatch" style="background:var(--${color})"></span>
            <span>${walletEscape(set.setNumber)} ${walletEscape(set.name)}</span>
            <span class="badge ${sealed ? "new" : "used"}">${sealed ? "New / Sealed" : "Built / Used"}</span></div>
            <div class="row-right"><span class="price">${walletMoney(set.currentValue)}</span><span class="delta ${set.profit >= 0 ? "up" : "down"}">${walletMoney(set.profit)}</span></div>`;
        top.append(row);
    });
}

async function loadPortfolio() {

    try {

        const response = await fetch(
            `${API_URL}/api/portfolio`,
            {
                method: "GET",
                credentials: "include"
            }
        );


        console.log(
            "Portfolio status:",
            response.status
        );


        if (
            response.status === 401 ||
            response.status === 403
        ) {

            console.log(
                "User is not logged in."
            );

            return;
        }


        if (!response.ok) {

            throw new Error(
                "Failed to load portfolio"
            );
        }


        const portfolio =
            await response.json();


        renderWalletSummary(portfolio);

        const container = document.getElementById("lego-container");
        container.replaceChildren();

        if (!portfolio.sets.length) {
            const empty = document.createElement("p");
            empty.className = "wallet-empty";
            empty.textContent = "No sets yet. Add a set to start tracking your collection.";
            container.appendChild(empty);
        }

        portfolio.sets.forEach(
            set => {

                const legoCard =
                    document.createElement(
                        "div"
                    );


                legoCard.className =
                    "lego-set";


                const sealed = set.condition === "NEW" || set.condition === "N";
                const gainClass = set.profit >= 0 ? "up" : "down";
                legoCard.innerHTML = `
                    <div class="wallet-card-brick" aria-hidden="true"><span></span><span></span><span></span></div>
                    <div class="wallet-card-body">
                        <div class="wallet-card-number">SET #${walletEscape(set.setNumber)}</div>
                        <h3>${walletEscape(set.name)}</h3>
                        <span class="badge ${sealed ? "new" : "used"}">${sealed ? "New / Sealed" : "Built / Used"}</span>
                        <dl class="wallet-card-data">
                            <dt>Purchase price</dt><dd>${walletMoney(set.purchasePrice)}</dd>
                            <dt>Estimated value</dt><dd>${walletMoney(set.currentValue)}</dd>
                            <dt>Unrealized gain</dt><dd class="delta ${gainClass}">${walletMoney(set.profit)}</dd>
                        </dl>
                        <div class="wallet-date-edit">
                            <label>Purchase date <input type="date" class="holding-purchase-date" max="${localToday()}" value="${walletEscape(set.purchaseDate || "")}"></label>
                            <button type="button" class="save-purchase-date">Save date</button>
                            <small class="holding-date-status" role="status">${set.purchaseDate ? "" : "Date needed for invested-capital history"}</small>
                        </div>
                        <div class="wallet-card-actions">
                            <button type="button" class="history-button">Price History</button>
                            <button type="button" class="remove-button">Remove</button>
                        </div>
                    </div>
                `;

                container.appendChild(
                    legoCard
                );

                const historyButton =
                    legoCard.querySelector(
                        ".history-button"
                    );


                historyButton.addEventListener(
                    "click",
                    () => {

                        openPriceHistory(
                            set
                        );
                    }
                );

                const dateInput = legoCard.querySelector(".holding-purchase-date");
                const dateButton = legoCard.querySelector(".save-purchase-date");
                const dateStatus = legoCard.querySelector(".holding-date-status");
                dateButton.addEventListener("click", async () => {
                    if (!dateInput.value || dateInput.value > localToday()) {
                        dateStatus.textContent = "Enter a valid purchase date.";
                        return;
                    }
                    dateButton.disabled = true;
                    try {
                        if (!csrfToken && !await refreshCsrfToken()) throw new Error("Security initialization failed.");
                        const res = await fetch(`${API_URL}/api/sets/${set.id}/purchase-date`, {
                            method:"PUT", credentials:"include",
                            headers:{"Content-Type":"application/json",...getCsrfHeaders()},
                            body:JSON.stringify({purchaseDate:dateInput.value})
                        });
                        if (!res.ok) throw new Error("Could not save date. Check the backend and session.");
                        await loadPortfolio();
                        await loadPortfolioHistory(activePortfolioPeriod());
                    } catch (error) { dateStatus.textContent = error.message; }
                    finally { dateButton.disabled = false; }
                });

                const removeButton =
                    legoCard.querySelector(
                        ".remove-button"
                    );


                removeButton.addEventListener(
                    "click",
                    async () => {

                        try {

                            if (!csrfToken) {

                                await refreshCsrfToken();
                            }


                            removeButton.disabled =
                                true;

                            removeButton.textContent =
                                "Removing...";


                            const response =
                                await fetch(
                                    `${API_URL}/api/sets/${set.id}`,
                                    {
                                        method: "DELETE",

                                        credentials:
                                            "include",

                                        headers: {
                                            ...getCsrfHeaders()
                                        }
                                    }
                                );


                            if (
                                response.status === 401 ||
                                response.status === 403
                            ) {

                                alert(
                                    "Your session expired or the security token is invalid. Please log in again."
                                );

                                await checkLogin();

                                return;
                            }


                            if (!response.ok) {

                                throw new Error(
                                    "Failed to remove LEGO set"
                                );
                            }


                            await loadPortfolio();
                            await loadPortfolioHistory(activePortfolioPeriod());


                        } catch (error) {

                            console.error(
                                "Error removing LEGO set:",
                                error
                            );


                        } finally {

                            removeButton.disabled =
                                false;

                            removeButton.textContent =
                                "Remove";
                        }

                    }
                );

            }
        );


    } catch (error) {

        console.error(
            "Error loading portfolio:",
            error
        );
    }

}


// ======================================================
// ADD LEGO SET
// ======================================================

document
    .getElementById("add-set-button")
    .addEventListener("click", async () => {

        const setNumber =
            document
                .getElementById("set-number")
                .value
                .trim();

        const purchasePrice =
            document
                .getElementById("purchase-price")
                .value;

        const condition =
            document
                .getElementById("condition")
                .value;

        const button =
            document.getElementById(
                "add-set-button"
            );


        if (!setNumber) {

            alert(
                "Please enter or scan a LEGO set number."
            );

            return;
        }


        if (!purchasePrice) {

            alert(
                "Please enter the purchase price."
            );

            return;
        }


        const loggedIn =
            await checkLogin();


        if (!loggedIn) {

            alert(
                "Please log in before adding a LEGO set."
            );

            return;
        }


        if (!csrfToken) {

            await refreshCsrfToken();
        }


        button.textContent =
            "Adding...";

        button.disabled =
            true;


        const purchaseDate = document.getElementById("purchase-date").value;
        if (!purchaseDate || purchaseDate > localToday()) {
            alert("Enter a valid purchase date.");
            button.textContent = "Add Set";
            button.disabled = false;
            return;
        }
        const newSet = {
            purchaseDate,

            setNumber:
                setNumber,

            purchasePrice:
                Number(purchasePrice),

            condition:
                condition
        };


        try {

            const response = await fetch(
                `${API_URL}/api/sets`,
                {
                    method: "POST",

                    credentials: "include",

                    headers: {
                        "Content-Type":
                            "application/json",

                        ...getCsrfHeaders()
                    },

                    body:
                        JSON.stringify(newSet)
                }
            );


            console.log(
                "Add set status:",
                response.status
            );


            if (
                response.status === 401 ||
                response.status === 403
            ) {

                alert(
                    "Your session expired or the security token is invalid. Please log in again."
                );

                await checkLogin();

                return;
            }


            if (!response.ok) {

                throw new Error(
                    "Failed to add LEGO set"
                );
            }


            document
                .getElementById("set-number")
                .value = "";


            document
                .getElementById("purchase-price")
                .value = "";


            document
                .getElementById("scan-status")
                .textContent = "";


            document.getElementById("purchase-date").value = localToday();
            await loadPortfolio();
            await loadPortfolioHistory(activePortfolioPeriod());


        } catch (error) {

            console.error(
                "Error adding LEGO set:",
                error
            );


            alert(
                "There was a problem adding the LEGO set."
            );


        } finally {

            button.textContent =
                "Add Set";

            button.disabled =
                false;
        }

    });

// ======================================================
// PRICE HISTORY CHART
// ======================================================

let priceHistoryChart = null;

let selectedHistorySet = null;


async function openPriceHistory(set) {

    selectedHistorySet =
        set;


    const modal =
        document.getElementById(
            "price-history-modal"
        );


    document.getElementById(
        "price-history-title"
    ).textContent =
        `${set.name} — Price History`;


    modal.style.display =
        "flex";


    document
        .querySelectorAll(
            ".history-period-button"
        )
        .forEach(button => {

            button.classList.remove(
                "active"
            );

            if (
                button.dataset.period === "6M"
            ) {

                button.classList.add(
                    "active"
                );
            }
        });


    await loadPriceHistory(
        set.id,
        "6M"
    );
}


// ======================================================
// LOAD PRICE HISTORY
// ======================================================

async function loadPriceHistory(
        setId,
        period) {

    const message =
        document.getElementById(
            "price-history-message"
        );


    const changeDisplay =
        document.getElementById(
            "price-history-change"
        );


    message.textContent =
        "Loading price history...";


    changeDisplay.textContent =
        "";


    try {

        const response = await fetch(
            `${API_URL}/api/sets/${setId}/history?period=${period}`,
            {
                method: "GET",
                credentials: "include"
            }
        );


        if (!response.ok) {

            throw new Error(
                "Could not load price history."
            );
        }


        const history =
            await response.json();


        console.log(
            "Price history:",
            history
        );


        if (
            !history ||
            history.length === 0
        ) {

            message.textContent =
                "No sales history is available for this period.";


            if (priceHistoryChart) {

                priceHistoryChart.destroy();

                priceHistoryChart =
                    null;
            }


            return;
        }


        message.textContent =
            "";


        renderPriceHistoryChart(
            history
        );


        updatePriceChange(
            history
        );


    } catch (error) {

        console.error(
            "Price history error:",
            error
        );


        message.textContent =
            "There was a problem loading price history.";
    }
}


// ======================================================
// RENDER PRICE HISTORY GRAPH
// ======================================================

function renderPriceHistoryChart(
        history) {

    const canvas =
        document.getElementById(
            "price-history-chart"
        );


    const labels =
        history.map(point => {

            const date =
                new Date(
                    point.date + "T00:00:00"
                );


            return date.toLocaleDateString(
                undefined,
                {
                    month: "short",
                    day: "numeric"
                }
            );
        });


    const values =
        history.map(
            point => point.value
        );


    const firstValue =
        values[0];

    const lastValue =
        values[
            values.length - 1
        ];


    const lineColor = "#1e7a3d";

    const fillColor = "rgba(30, 122, 61, 0.10)";


    if (priceHistoryChart) {

        priceHistoryChart.destroy();
    }


    priceHistoryChart =
        new Chart(
            canvas,
            {

                type: "line",

                data: {

                    labels: labels,

                    datasets: [
                        {

                            label:
                                "Estimated Market Value",

                            data:
                                values,

                            borderColor:
                                lineColor,

                            backgroundColor:
                                fillColor,

                            fill:
                                true,

                            tension:
                                0.25,

                            pointRadius:
                                4,

                            pointHoverRadius:
                                7,

                            borderWidth:
                                3
                        }
                    ]
                },


                options: {

                    responsive:
                        true,

                    maintainAspectRatio:
                        false,

                    interaction: {
                        intersect: false,
                        mode: "index"
                    },

                    plugins: {

                        legend: {
                            display: false
                        },

                        tooltip: {

                            callbacks: {

                                label:
                                    function(context) {

                                        return (
                                            "$" +
                                            context.parsed.y
                                                .toFixed(2)
                                        );
                                    }
                            }
                        }
                    },

scales: {

    x: {

        grid: {
            display: false
        },

        border: {
            display: false
        },

        ticks: {
            color: "#6b7280"
        }
    },


    y: {

        border: {
            display: false
        },

        grid: {
            color: "#f0f0f0"
        },

        ticks: {

            color: "#6b7280",

            callback:
                function(value) {

                    return (
                        "$" +
                        value
                    );
                }
        }
    }
}
                }
            }
        );
}


// ======================================================
// PRICE CHANGE
// ======================================================

function updatePriceChange(
        history) {

    const changeDisplay =
        document.getElementById(
            "price-history-change"
        );


    if (history.length < 2) {

        changeDisplay.textContent =
            "Not enough data to calculate change.";

        return;
    }


    const firstValue =
        history[0].value;


    const lastValue =
        history[
            history.length - 1
        ].value;


    const dollarChange =
        lastValue - firstValue;


    const percentChange =
        (
            dollarChange /
            firstValue
        ) * 100;


    const sign =
        dollarChange >= 0
            ? "+"
            : "";


    changeDisplay.textContent =
        `${sign}$${dollarChange.toFixed(2)} (${sign}${percentChange.toFixed(2)}%)`;


    changeDisplay.style.color =
        dollarChange >= 0
            ? "#1e7a3d"
            : "#c31f2c";
}


// ======================================================
// PERIOD BUTTONS
// ======================================================

document
    .querySelectorAll(
        ".history-period-button"
    )
    .forEach(button => {

        button.addEventListener(
            "click",
            async () => {

                if (!selectedHistorySet) {
                    return;
                }


                document
                    .querySelectorAll(
                        ".history-period-button"
                    )
                    .forEach(otherButton => {

                        otherButton.classList.remove(
                            "active"
                        );
                    });


                button.classList.add(
                    "active"
                );


                await loadPriceHistory(
                    selectedHistorySet.id,
                    button.dataset.period
                );
            }
        );
    });


// ======================================================
// CLOSE PRICE HISTORY
// ======================================================

document
    .getElementById(
        "close-price-history"
    )
    .addEventListener(
        "click",
        () => {

            document.getElementById(
                "price-history-modal"
            ).style.display =
                "none";
        }
    );


document
    .getElementById(
        "price-history-modal"
    )
    .addEventListener(
        "click",
        event => {

            if (
                event.target.id ===
                "price-history-modal"
            ) {

                event.currentTarget.style.display =
                    "none";
            }
        }
    );
// ======================================================
// PORTFOLIO HISTORY
// ======================================================

let portfolioHistoryChart = null;


// ======================================================
// LOAD PORTFOLIO HISTORY
// ======================================================

let walletHistoryRequest = 0;
async function loadPortfolioHistory(period = "6M") {
    const request = ++walletHistoryRequest;
    const message = document.getElementById("portfolio-history-message");
    const changeDisplay = document.getElementById("portfolio-history-change");
    message.textContent = "Loading portfolio history...";
    changeDisplay.textContent = "";
    try {
        const response = await fetch(`${API_URL}/api/portfolio/investment-history?period=${encodeURIComponent(period)}`, {method:"GET",credentials:"include"});
        if (!response.ok) throw new Error("Could not load portfolio history.");
        const data = await response.json();
        if (request !== walletHistoryRequest) return;
        const points = Array.isArray(data.points) ? data.points : [];
        if (portfolioHistoryChart) {portfolioHistoryChart.destroy();portfolioHistoryChart=null;}
        if (data.undatedHoldings > 0) {
            message.textContent = `Add purchase dates to ${data.undatedHoldings} holding(s) below to enable invested-capital history. Showing reconstructed market history only.`;
        } else {
            message.textContent = points.length ? "Gaps indicate unavailable historical market estimates." : "Add a set to start your history.";
        }
        if (!points.length) return;
        renderPortfolioHistoryChart(points,data.dated);
        const last=points[points.length-1];
        if(data.dated && Number.isFinite(last.value) && Number.isFinite(last.investedCapital)){
            const gain=last.value-last.investedCapital;
            const rate=last.investedCapital>0 ? ` (${(100*gain/last.investedCapital).toFixed(2)}%)` : "";
            changeDisplay.textContent="Unrealized gain: "+walletMoney(gain)+rate;
            changeDisplay.style.color=gain>=0?"#1e7a3d":"#c31f2c";
        }else if(!data.dated){
            changeDisplay.textContent="Reconstructed market value";
            changeDisplay.style.color="#24231c";
        }
    } catch(error){
        if(request!==walletHistoryRequest)return;
        console.error("Portfolio history error:",error);
        if(portfolioHistoryChart){portfolioHistoryChart.destroy();portfolioHistoryChart=null;}
        message.textContent="Could not load portfolio history. Confirm the updated Java backend is running.";
    }
}

function renderPortfolioHistoryChart(history,dated){
    const canvas=document.getElementById("portfolio-history-chart");
    const labels=history.map(p=>p.date);
    const datasets=[{label:"Market value (estimated)",data:history.map(p=>p.value),borderColor:"#1e7a3d",backgroundColor:"#1e7a3d",fill:false,tension:0,pointRadius:0,pointHoverRadius:5,borderWidth:3,spanGaps:false}];
    if(dated)datasets.push({label:"Invested capital",data:history.map(p=>p.investedCapital),borderColor:"#1a5fb4",backgroundColor:"#1a5fb4",fill:false,stepped:"after",pointRadius:0,pointHoverRadius:5,borderWidth:2});
    portfolioHistoryChart=new Chart(canvas,{type:"line",data:{labels,datasets},options:{
        responsive:true,maintainAspectRatio:false,interaction:{intersect:false,mode:"index"},
        plugins:{legend:{display:true,position:"bottom",labels:{usePointStyle:true}},tooltip:{callbacks:{label:ctx=>ctx.dataset.label+": "+walletMoney(ctx.parsed.y)}}},
        scales:{x:{grid:{display:false},ticks:{maxTicksLimit:8,callback:function(value){return new Date(this.getLabelForValue(value)+"T00:00:00").toLocaleDateString(undefined,{month:"short",day:"numeric"});}}},y:{beginAtZero:true,grid:{color:"#f0f0f0"},ticks:{callback:value=>walletMoney(value)}}}
    }});
}

// ======================================================
// PORTFOLIO PERIOD BUTTONS
// ======================================================

document
    .querySelectorAll(
        ".portfolio-period-button"
    )
    .forEach(button => {

        button.addEventListener(
            "click",
            async () => {

                document
                    .querySelectorAll(
                        ".portfolio-period-button"
                    )
                    .forEach(otherButton => {

                        otherButton.classList.remove(
                            "active"
                        );
                    });


                button.classList.add(
                    "active"
                );


                await loadPortfolioHistory(
                    button.dataset.period
                );
            }
        );
    });

// ======================================================
// START APPLICATION
// ======================================================

async function startApplication() {

    /*
     * CSRF must be loaded before any POST,
     * PUT or DELETE operation can occur.
     */
    await refreshCsrfToken();


    const loggedIn =
        await checkLogin();


   if (loggedIn) {

    await loadPortfolio();

    await loadPortfolioHistory(
        "6M"
    );
    } else {

        console.log(
            "No active login session."
        );
    }

}


document.getElementById("purchase-date").value = localToday();
document.getElementById("purchase-date").max = localToday();
// Prefill manual entry from Marketplace, but never create a holding automatically.
const marketParams = new URLSearchParams(window.location.search);
const marketSet = marketParams.get("set");
const marketCondition = marketParams.get("condition");
if (marketSet && /^[0-9]{4,7}$/.test(marketSet)) {
    document.getElementById("set-number").value = marketSet;
    if (marketCondition === "NEW" || marketCondition === "USED") {
        document.getElementById("condition").value = marketCondition;
    }
}
startApplication();