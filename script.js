const form = document.getElementById("ticketForm");

const description = document.getElementById("description");
const characterCount = document.getElementById("characterCount");

const attachment = document.getElementById("attachment");
const fileName = document.getElementById("fileName");

const clearButton = document.getElementById("clearButton");

const successMessage = document.getElementById("successMessage");
const ticketId = document.getElementById("ticketId");


// =========================
// CHARACTER COUNTER
// =========================

description.addEventListener("input", () => {
    characterCount.textContent = description.value.length;
});


// =========================
// FILE SELECTION
// =========================

attachment.addEventListener("change", () => {

    if (!attachment.files.length) {
        fileName.textContent =
            "PNG, JPG, PDF, DOC or TXT — Max 5MB";

        return;
    }

    const file = attachment.files[0];

    // Frontend file-size validation
    const maxSize = 5 * 1024 * 1024;

    if (file.size > maxSize) {

        alert("File is too large. Maximum file size is 5MB.");

        attachment.value = "";

        fileName.textContent =
            "PNG, JPG, PDF, DOC or TXT — Max 5MB";

        return;
    }

    fileName.textContent = file.name;
});


// =========================
// CLEAR FORM
// =========================

clearButton.addEventListener("click", () => {

    form.reset();

    characterCount.textContent = "0";

    fileName.textContent =
        "PNG, JPG, PDF, DOC or TXT — Max 5MB";

    successMessage.hidden = true;
});


// =========================
// SUBMIT TICKET
// =========================

form.addEventListener("submit", (event) => {

    event.preventDefault();

    // Basic validation
    const title = document.getElementById("title").value.trim();
    const category = document.getElementById("category").value;
    const priority = document.getElementById("priority").value;
    const issue = description.value.trim();

    if (!title || !category || !priority || !issue) {

        alert("Please complete all required fields.");

        return;
    }


    // Generate temporary ticket ID
    // This will eventually come from the backend/database.
    const randomNumber =
        Math.floor(1000 + Math.random() * 9000);

    const generatedTicketId =
        `TKT-${new Date().getFullYear()}-${randomNumber}`;

    ticketId.textContent = generatedTicketId;


    // Show success message
    successMessage.hidden = false;


    // Reset form
    form.reset();

    characterCount.textContent = "0";

    fileName.textContent =
        "PNG, JPG, PDF, DOC or TXT — Max 5MB";


    // Scroll to success message
    successMessage.scrollIntoView({
        behavior: "smooth",
        block: "center"
    });
});