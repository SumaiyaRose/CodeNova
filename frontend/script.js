// Get HTML elements
const runBtn = document.getElementById("runBtn");
const clearBtn = document.getElementById("clearBtn");
const codeEditor = document.getElementById("codeEditor");
const languageSelect = document.getElementById("language");
const output = document.getElementById("output");
const phases = document.getElementById("phases");

// Run button
runBtn.addEventListener("click", async function () {
    const code = codeEditor.value;
    const language = languageSelect.value;

    if (code.trim() === "") {
        output.textContent = "Please write some code first.";
        return;
    }

    output.textContent = "Processing...";
    phases.textContent = "Connecting to CodeNova backend...";

    try {
        const response = await fetch("/api/compile", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                code: code,
                language: language
            })
        });

        const result = await response.json();

        output.textContent = result.output || result.error || "No output.";

        phases.textContent = result.phases
            ? JSON.stringify(result.phases, null, 2)
            : "Compiler phase information will appear here.";

    } catch (error) {
        output.textContent = "Error connecting to the backend.";
        phases.textContent = error.message;
    }
});

// Clear button
clearBtn.addEventListener("click", function () {
    codeEditor.value = "";
    output.textContent = "Your program output will appear here.";
    phases.textContent = "Compiler phase results will appear here.";
});