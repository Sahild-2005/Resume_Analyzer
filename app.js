// app.js

import { initializeApp } from "https://www.gstatic.com/firebasejs/12.2.1/firebase-app.js";
import { getAuth, createUserWithEmailAndPassword, signInWithEmailAndPassword, signOut } from "https://www.gstatic.com/firebasejs/12.2.1/firebase-auth.js";

// --- START: Firebase Configuration ---
const firebaseConfig = {
    // IMPORTANT: REPLACE with your actual Firebase configuration keys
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
// --- END: Firebase Configuration ---

// --- Flask Server Endpoints ---
const FLASK_SERVER_BASE_URL = "http://127.0.0.1:5000";
const FLASK_UPLOAD_URL = `${FLASK_SERVER_BASE_URL}/analyze`;
const FLASK_SAVE_APP_URL = `${FLASK_SERVER_BASE_URL}/api/save_application_details`;

// --- UI Elements ---
const email = document.getElementById("email");
const password = document.getElementById("password");
const message = document.getElementById("message");
const loginModal = document.getElementById("loginModal");
const openLogin = document.getElementById("openLogin");
const logoutBtn = document.getElementById("logoutBtn");
const welcomeMessage = document.getElementById("welcomeMessage");

// File Upload Elements (Step 1)
const resumeUpload = document.getElementById("resume-upload");
const uploadLabel = document.getElementById("upload-label");
const fileNameDisplay = document.getElementById("file-name");
const uploadContainer = document.getElementById("upload-container");
const analyzeUnauthBtn = document.getElementById("analyze-unauth-btn");

// Job Details Elements (Step 2)
const jobDetailsSection = document.getElementById("job-details-section");
const uploadedFileId = document.getElementById("uploaded-file-id");
const applicationForm = document.getElementById("application-form");
const analysisMessage = document.getElementById("analysis-message");
const resumeIframe = document.getElementById("resume-iframe");

// --- Auth Handling Functions ---

// Function to update the UI after successful login or session restore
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
    welcomeMessage.classList.add("welcome-banner");
    welcomeMessage.style.display = "block";
};

// --- NEW: Firebase Authentication State Listener ---
// This is the CRITICAL part that fixes the "logging out" bug on page reloads/events.
auth.onAuthStateChanged(user => {
    if (user) {
        // User is signed in from a stored session (prevents logout bug)
        handleLoginSuccess(user.email);
        // console.log("User session restored:", user.email);
    } else {
        // No user is signed in (initial state or after explicit logout)
        openLogin.style.display = "inline-block";
        logoutBtn.style.display = "none";
        uploadContainer.style.display = "none";
        analyzeUnauthBtn.style.display = "block";
        welcomeMessage.classList.remove("welcome-banner");
        welcomeMessage.style.display = "none";
        jobDetailsSection.style.display = "none";
        // console.log("No user session.");
    }
});
// ----------------------------------------------------


// --- Existing Auth Event Listeners ---
openLogin.addEventListener("click", () => { loginModal.style.display = "flex"; });
analyzeUnauthBtn.addEventListener("click", () => {
    loginModal.style.display = "flex";
    message.innerText = "Please log in to analyze your resume.";
});

document.getElementById("signupBtn").addEventListener("click", () => {
    createUserWithEmailAndPassword(auth, email.value, password.value)
        .then(userCredential => handleLoginSuccess(userCredential.user.email))
        .catch(error => message.innerText = `❌ Firebase: Error (${error.code}).`);
});

document.getElementById("loginBtn").addEventListener("click", () => {
    signInWithEmailAndPassword(auth, email.value, password.value)
        .then(userCredential => handleLoginSuccess(userCredential.user.email))
        .catch(error => message.innerText = `❌ Firebase: Error (${error.code}).`);
});

logoutBtn.addEventListener("click", () => {
    signOut(auth).then(() => {
        // The onAuthStateChanged listener handles the UI updates after signOut
    });
});


// --- STEP 1: Resume Upload Logic (Unchanged from last working version) ---
resumeUpload.addEventListener("change", async (event) => {
    const file = event.target.files[0];
    
    fileNameDisplay.textContent = "";
    jobDetailsSection.style.display = "none"; 

    if (file) {
        uploadLabel.textContent = "Processing...";
        fileNameDisplay.textContent = `File Selected: ${file.name} - Uploading...`;
        
        const formData = new FormData();
        formData.append("resumeFile", file); 
        
        try {
            const response = await fetch(FLASK_UPLOAD_URL, {
                method: 'POST',
                body: formData, 
            });

            const data = await response.json();

            if (response.ok) {
                uploadLabel.textContent = "File Uploaded! ✅";
                fileNameDisplay.textContent = `Resume is ready. Now, enter the job details below.`;
                
                const fileId = data.fileId; 
                 const filename = data.filename;
                uploadedFileId.value = fileId; 

                 resumeIframe.src = `${FLASK_SERVER_BASE_URL}/files/${filename}`; 
                
                // TRANSITION: Hide upload, show job details form
                uploadContainer.style.display = "none"; 
                jobDetailsSection.style.display = "block"; 
                analysisMessage.textContent = 'Enter job details and click "Start Analysis."';

            } else {
                uploadLabel.textContent = "Analyze Your Resume";
                fileNameDisplay.textContent = `❌ Upload Failed: ${data.error || 'Unknown Server Error'}`;
            }

        } catch (error) {
            uploadLabel.textContent = "Analyze Your Resume";
            fileNameDisplay.textContent = `❌ Network Request Failed: Server connection error. Is the Python server running at ${FLASK_UPLOAD_URL}?`;
            console.error("Fetch Error:", error);
        }
    }
});


// --- STEP 2: Job Details Submission Logic (Unchanged) ---
applicationForm.addEventListener('submit', async function(e) {
    e.preventDefault();
    
    const formData = new FormData(e.target);
    const data = {};
    formData.forEach((value, key) => { data[key] = value; });
    
    analysisMessage.textContent = 'Submitting job details and starting analysis...';
    
    try {
        const response = await fetch(FLASK_SAVE_APP_URL, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(data)
        });

        const result = await response.json();

        if (response.ok) {
            // SUCCESS: Display the match score and summary from the AI
            analysisMessage.innerHTML = `
                🎉 **SUCCESS!** Application ID: ${result.application_id} <br>
                **Match Score:** ${result.match_score || 'N/A'}% <br>
                **AI Summary:** ${result.message || 'Analysis Complete!'}
            `;
            
        } else {
            // ERROR saving details
            analysisMessage.textContent = `❌ Error saving details: ${result.message || 'Unknown error'}`;
        }

    } catch (error) {
        analysisMessage.textContent = '❌ Network error during submission. Check your server.';
        console.error('Submission error:', error);
    }
});