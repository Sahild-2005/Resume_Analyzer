// app.js

import { initializeApp } from "https://www.gstatic.com/firebasejs/12.2.1/firebase-app.js";
import {
    getAuth,
    createUserWithEmailAndPassword,
    signInWithEmailAndPassword,
    signOut
} from "https://www.gstatic.com/firebasejs/12.2.1/firebase-auth.js";

// ---------------- FIREBASE CONFIG ----------------
const firebaseConfig = {
    apiKey: "AIzaSyAl9CJMyG7SHVgWHCroT0GSNUJQpF4iUbU",
    authDomain: "esumeanalyzer.firebaseapp.com",
    projectId: "esumeanalyzer",
    storageBucket: "esumeanalyzer.firebasestorage.app",
    messagingSenderId: "868701685108",
    appId: "1:868701685108:web:39681885fd75c74053d821",
    measurementId: "G-XSBB4L74K3"
};

const app = initializeApp(firebaseConfig);
const auth = getAuth(app);

// ---------------- FLASK ENDPOINTS ----------------
const FLASK_SERVER_BASE_URL = "http://127.0.0.1:5000";
const FLASK_UPLOAD_URL = `${FLASK_SERVER_BASE_URL}/analyze`;
const FLASK_SAVE_APP_URL = `${FLASK_SERVER_BASE_URL}/api/save_application_details`;

// ---------------- UI ELEMENTS ----------------
const email = document.getElementById("email");
const password = document.getElementById("password");
const message = document.getElementById("message");
const loginModal = document.getElementById("loginModal");
const openLogin = document.getElementById("openLogin");
const logoutBtn = document.getElementById("logoutBtn");
const welcomeMessage = document.getElementById("welcomeMessage");

const resumeUpload = document.getElementById("resume-upload");
const uploadLabel = document.getElementById("upload-label");
const fileNameDisplay = document.getElementById("file-name");
const uploadContainer = document.getElementById("upload-container");
const analyzeUnauthBtn = document.getElementById("analyze-unauth-btn");

const jobDetailsSection = document.getElementById("job-details-section");
const uploadedFileId = document.getElementById("uploaded-file-id");
const applicationForm = document.getElementById("application-form");
const analysisMessage = document.getElementById("analysis-message");
const resumeIframe = document.getElementById("resume-iframe");

// ---------------- AUTH HANDLING ----------------
const handleLoginSuccess = (userEmail) => {
    message.innerText = "";
    loginModal.style.display = "none";
    openLogin.style.display = "none";
    logoutBtn.style.display = "inline-block";
    uploadContainer.style.display = "block";
    analyzeUnauthBtn.style.display = "none";

    const bannerIcon = welcomeMessage.querySelector('.banner-icon');
    const bannerText = welcomeMessage.querySelector('.banner-text');

    bannerIcon.textContent = '👋';
    bannerText.textContent = `Welcome, ${userEmail}`;

    welcomeMessage.style.display = "flex";
};



auth.onAuthStateChanged(user => {
    if (user) {
        handleLoginSuccess(user.email);
    } else {
        openLogin.style.display = "inline-block";
        logoutBtn.style.display = "none";
        uploadContainer.style.display = "none";
        analyzeUnauthBtn.style.display = "block";
        welcomeMessage.style.display = "none";
        jobDetailsSection.style.display = "none";
    }
});

openLogin.addEventListener("click", () => loginModal.style.display = "flex");
analyzeUnauthBtn.addEventListener("click", () => {
    loginModal.style.display = "flex";
    message.innerText = "Please log in to analyze your resume.";
});

document.getElementById("signupBtn").addEventListener("click", () => {
    createUserWithEmailAndPassword(auth, email.value, password.value)
        .then(userCredential => handleLoginSuccess(userCredential.user.email))
        .catch(error => message.innerText = error.message);
});

document.getElementById("loginBtn").addEventListener("click", () => {
    signInWithEmailAndPassword(auth, email.value, password.value)
        .then(userCredential => handleLoginSuccess(userCredential.user.email))
        .catch(error => message.innerText = error.message);
});

logoutBtn.addEventListener("click", () => signOut(auth));

// ---------------- STEP 1: RESUME UPLOAD ----------------
resumeUpload.addEventListener("change", async (event) => {
    const file = event.target.files[0];
    if (!file) return;

    uploadLabel.textContent = "Uploading...";
    const formData = new FormData();
    formData.append("resumeFile", file);

    try {
        const response = await fetch(FLASK_UPLOAD_URL, {
            method: "POST",
            body: formData
        });

        const data = await response.json();

        if (response.ok) {
            uploadedFileId.value = data.fileId;
            resumeIframe.src = `${FLASK_SERVER_BASE_URL}/files/${data.filename}`;

            uploadContainer.style.display = "none";
            jobDetailsSection.style.display = "block";
            analysisMessage.textContent = "Enter job details and check ATS score.";
        } else {
            fileNameDisplay.textContent = data.error;
        }
    } catch (err) {
        fileNameDisplay.textContent = "Server error. Is Flask running?";
    }
});

// ---------------- STEP 2: ATS ANALYSIS ----------------
applicationForm.addEventListener("submit", async (e) => {
    e.preventDefault();

    const formData = new FormData(applicationForm);
    const payload = {};
    formData.forEach((value, key) => payload[key] = value);

    analysisMessage.textContent = "Running ATS analysis...";

    try {
        const response = await fetch(FLASK_SAVE_APP_URL, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });

        const result = await response.json();

        if (response.ok) {
            analysisMessage.innerHTML = `
                <div class="ats-result">
                    <h3>📊 ATS Evaluation Result</h3>
                    <p><b>Application ID:</b> ${result.application_id}</p>
                    <p><b>Company:</b> ${result.company}</p>
                    <p><b>ATS Score:</b> ${result.ats_score}%</p>
                    <p><b>Status:</b> ${result.status}</p>
                </div>
            `;
        } else {
            analysisMessage.textContent = result.message || "ATS analysis failed.";
        }

    } catch (error) {
        analysisMessage.textContent = "Network error. Please try again.";
        console.error(error);
    }
});
