const form = document.getElementById("upload-form");
const resultDiv = document.getElementById("result");
const detailsDiv = document.getElementById("details");
const loadingDiv = document.getElementById("loading");

form.addEventListener("submit", async (e) => {

    e.preventDefault();

    const fileInput = document.getElementById("image-input");
    const file = fileInput.files[0];

    if (!file) return;

    loadingDiv.classList.remove("hidden");
    resultDiv.innerText = "";
    detailsDiv.innerText = "";

    const formData = new FormData();
    formData.append("image", file);

    try {

        const response = await fetch("https://YOUR-BACKEND-URL/analyze", {
            method: "POST",
            body: formData
        });

        const data = await response.json();

        loadingDiv.classList.add("hidden");

        if (data.error) {
            resultDiv.innerText = "Error: " + data.error;
            return;
        }

        resultDiv.innerText = data.verdict;
        resultDiv.classList.remove("clean", "stego");

        if (data.verdict === "STEGO") {
            resultDiv.classList.add("stego");
        } else {
            resultDiv.classList.add("clean");
        }

        detailsDiv.innerText = data.explanation.join("\n");

    } catch (err) {
        loadingDiv.classList.add("hidden");
        resultDiv.innerText = "Server error.";
    }
});
