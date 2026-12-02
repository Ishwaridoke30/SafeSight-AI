
    // DOCUMENT INTELLIGENCE - PDF UPLOAD AND AI ANALYSIS

    const documentInput = document.getElementById("document-input");

    const documentUploadButton =
        document.getElementById("document-upload-button");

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


    documentUploadButton.addEventListener("click", async function () {

        const file = documentInput.files[0];

        if (!file) {
            documentStatus.textContent = "Please select a PDF first.";
            return;
        }

        if (!file.name.toLowerCase().endsWith(".pdf")) {
            documentStatus.textContent = "Only PDF files are supported.";
            return;
        }

        if (file.size > 10 * 1024 * 1024) {
            documentStatus.textContent =
                "PDF size must not exceed 10 MB.";
            return;
        }

        const formData = new FormData();
        formData.append("file", file);

        documentUploadButton.disabled = true;

        documentStatus.textContent =
            "Uploading and analysing your PDF. Please wait...";

        documentResults.style.display = "none";

        try {

            const response = await fetch(
                "http://127.0.0.1:8000/documents/analyze",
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

            if (!data.success) {
                throw new Error(
                    "Document processing was unsuccessful."
                );
            }

            // Display uploaded document

            uploadedDocuments.replaceChildren();

            const item = document.createElement("div");
            item.className = "document-item";

            const title = document.createElement("strong");
            title.textContent = data.file_name || file.name;

            const details = document.createElement("p");

            details.textContent =
                "Successfully processed | " +
                (data.total_pages ?? "N/A") + " pages | " +
                (data.word_count ?? 0) + " words";

            item.append(title, details);

            uploadedDocuments.appendChild(item);


            // Display page count

            documentPages.textContent =
                "Pages: " + (data.total_pages ?? "N/A");


            // Display word count

            documentWords.textContent =
                "Words: " + (data.word_count ?? 0);


            // Display analysis source

            analysisSource.textContent =
                data.analysis_source || "Not available";


            // Display safety analysis

            documentAnalysis.textContent =
                data.analysis || "No analysis was returned.";


            // Display extracted document text

            documentSummary.textContent =
                data.extracted_text ||
                "No extracted text available.";


            // Show results

            documentResults.style.display = "block";

            documentStatus.textContent =
                "Document uploaded and analysed successfully!";

        } catch (error) {

            console.error(
                "Document Intelligence Error:",
                error
            );

            documentStatus.textContent = error.message;

        } finally {

            documentUploadButton.disabled = false;

        }

    });
