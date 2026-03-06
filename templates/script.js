/**
 * StegoGuard Global JavaScript
 * Animations and general utilities.
 */

console.log("%c StegoGuard UI Loaded \n System Secure.", "background: #0b0f19; color: #00ff9c; font-size: 16px; font-weight: bold; border: 1px solid #00ff9c; padding: 10px; border-radius: 5px;");

// General purpose utility functions can go here.
// Core form interactions have been moved to inline scripts within the HTML templates 
// to properly handle Jinja2 template rendering and server-side responses.

document.addEventListener("DOMContentLoaded", () => {
    // Reveal cards smoothly
    const cards = document.querySelectorAll('.card');
    cards.forEach((card, index) => {
        card.style.animationDelay = `${index * 0.1}s`;
    });
});
