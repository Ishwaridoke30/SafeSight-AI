
const API_BASE = "http://127.0.0.1:8000";

// =====================================
// LOGIN AND REGISTRATION
// =====================================

const authForm = document.getElementById("auth-form");
const switchButton = document.getElementById("switch-button");

if (authForm && switchButton) {
    let isRegister = false;

    const formTitle = document.getElementById("form-title");
    const formDescription = document.getElementById("form-description");
    const nameGroup = document.getElementById("name-group");
    const fullNameInput = document.getElementById("full-name");
    const emailInput = document.getElementById("email");
    const passwordInput = document.getElementById("password");
    const submitButton = document.getElementById("submit-button");
    const switchLabel = document.getElementById("switch-label");
    const message = document.getElementById("message");

    switchButton.addEventListener("click", () => {
        isRegister = !isRegister;

        message.textContent = "";
        nameGroup.hidden = !isRegister;
        fullNameInput.required = isRegister;

        formTitle.textContent = isRegister
            ? "Create Account"
            : "Welcome Back";

        formDescription.textContent = isRegister
            ? "Register for your safety dashboard"
            : "Login to your safety dashboard";

        submitButton.textContent = isRegister
            ? "Register"
            : "Login";

        switchLabel.textContent = isRegister
            ? "Already have an account?"
            : "Don't have an account?";

        switchButton.textContent = isRegister
            ? "Login"
            : "Register";
    });

    authForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        message.textContent = "Please wait...";
        submitButton.disabled = true;

        const email = emailInput.value.trim();
        const password = passwordInput.value;

        const requestData = isRegister
            ? {
                full_name: fullNameInput.value.trim(),
                email: email,
                password: password
            }
            : {
                email: email,
                password: password
            };

        const endpoint = isRegister
            ? "/auth/register"
            : "/auth/login";

        try {
            const response = await fetch(`${API_BASE}${endpoint}`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(requestData)
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.detail || data.message || "Request failed"
                );
            }

            if (isRegister) {
                message.textContent =
                    "Registration successful! Please login.";

                authForm.reset();
                switchButton.click();
            } else {
                if (!data.access_token) {
                    throw new Error("Login token was not received.");
                }

                localStorage.setItem(
                    "safesight_token",
                    data.access_token
                );

                message.textContent = "Login successful!";

                window.location.href = "dashboard.html";
            }

        } catch (error) {
            message.textContent = error.message;
            console.error("Authentication error:", error);
        } finally {
            submitButton.disabled = false;
        }
    });
}


// =====================================
// DOCUMENT INTELLIGENCE
// =====================================

const documentInput = document.getElementById("document-input");
const documentUploadButton =
    document.getElementById("document-upload-button");

if (documentUploadButton && documentInput) {

    const documentStatus =
        document.getElementById("document-status");

    const uploadedDocuments =
        document.getElementById("uploaded-documents");

    const documentResults =
        document.getElementById("document-results");

    const documentSummary =
        document.getElementById("document-summary");

    const documentPages =
        document.getElementById("document-pages");

    const documentWords =
        document.getElementById("document-words");

    const analysisSource =
        document.getElementById("analysis-source");

    const documentAnalysis =
        document.getElementById("document-analysis");

    documentUploadButton.addEventListener("click", async () => {

        const file = documentInput.files[0];

        if (!file) {
            documentStatus.textContent =
                "Please select a document first.";
            return;
        }

        const allowedExtensions = [".pdf", ".docx"];

        const extension = file.name
            .substring(file.name.lastIndexOf("."))
            .toLowerCase();

        if (!allowedExtensions.includes(extension)) {
            documentStatus.textContent =
                "Please upload a PDF or DOCX file.";
            return;
        }

        if (file.size > 10 * 1024 * 1024) {
            documentStatus.textContent =
                "File size must be below 10 MB.";
            return;
        }

        const formData = new FormData();
        formData.append("file", file);

        documentUploadButton.disabled = true;
        documentStatus.textContent = "Analyzing document...";

        try {
            const response = await fetch(
                `${API_BASE}/documents/analyze`,
                {
                    method: "POST",
                    body: formData
                }
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.detail || "Document analysis failed."
                );
            }

            documentStatus.textContent =
                "Document analysis completed successfully!";

            if (uploadedDocuments) {
                uploadedDocuments.textContent = file.name;
            }

            if (documentPages) {
                documentPages.textContent = data.pages ?? "N/A";
            }

            if (documentWords) {
                documentWords.textContent = data.words ?? "N/A";
            }

            if (analysisSource) {
                analysisSource.textContent =
                    data.analysis_source ?? "Available";
            }

            if (documentSummary) {
                documentSummary.textContent =
                    data.summary ?? "No summary available.";
            }

            if (documentAnalysis) {
                documentAnalysis.textContent =
                    data.analysis ?? data.result ?? "No analysis available.";
            }

            if (documentResults) {
                documentResults.hidden = false;
            }

        } catch (error) {
            documentStatus.textContent = error.message;
            console.error("Document analysis error:", error);
        } finally {
            documentUploadButton.disabled = false;
        }
    });
}
