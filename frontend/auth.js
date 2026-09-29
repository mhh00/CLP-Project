/* =========================================================
   AUTHENTICATION
========================================================= */


/* =========================================================
   CHECK CURRENT SESSION
========================================================= */

async function checkExistingSession() {

    try {

        const response =
            await fetch(
                "/api/auth/me",
                {
                    method: "GET",
                    credentials: "same-origin"
                }
            );


        if (response.ok) {

            window.location.href =
                "dashboard.html";
        }

    } catch (error) {

        console.error(
            "Unable to check session:",
            error
        );
    }
}


/* =========================================================
   LOGIN
========================================================= */

function setupLoginForm() {

    const form =
        document.getElementById(
            "loginForm"
        );


    if (!form) {
        return;
    }


    const username =
        document.getElementById(
            "username"
        );


    const password =
        document.getElementById(
            "password"
        );


    const loginButton =
        document.getElementById(
            "loginButton"
        );


    const loginError =
        document.getElementById(
            "loginError"
        );


    form.addEventListener(
        "submit",
        async (event) => {

            event.preventDefault();


            loginError.hidden =
                true;


            const usernameValue =
                username.value.trim();


            const passwordValue =
                password.value;


            if (
                !usernameValue ||
                !passwordValue
            ) {

                loginError.textContent =
                    "Please enter your username and password.";

                loginError.hidden =
                    false;

                return;
            }


            loginButton.disabled =
                true;


            loginButton.textContent =
                "Signing in...";


            try {

                const response =
                    await fetch(
                        "/api/auth/login",
                        {
                            method: "POST",

                            headers: {
                                "Content-Type":
                                    "application/json"
                            },

                            credentials:
                                "same-origin",

                            body:
                                JSON.stringify({
                                    username:
                                        usernameValue,

                                    password:
                                        passwordValue
                                })
                        }
                    );


                const data =
                    await response.json();


                if (!response.ok) {

                    loginError.textContent =
                        data.message ||
                        "Invalid username or password.";

                    loginError.hidden =
                        false;

                    return;
                }


                window.location.href =
                    "dashboard.html";

            } catch (error) {

                console.error(
                    "Login error:",
                    error
                );


                loginError.textContent =
                    "Unable to connect to the server.";

                loginError.hidden =
                    false;

            } finally {

                loginButton.disabled =
                    false;

                loginButton.textContent =
                    "Sign In";
            }

        }
    );
}


/* =========================================================
   INITIALIZATION
========================================================= */

document.addEventListener(
    "DOMContentLoaded",
    () => {

        checkExistingSession();

        setupLoginForm();

    }
);