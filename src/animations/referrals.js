export function initReferralNexus(count = 4) {
    const container = document.getElementById('referral-nexus');
    if (!container) return;

    // Viewbox is 80x60 to allow more horizontal room
    const width = 80;
    const height = 60;
    
    // Dynamic scaling: smaller icons if there are many, bigger if there's only one.
    // For 4 icons, scale 0.35-0.4 is good.
    const scale = Math.min(0.8, 1.6 / (count || 1));
    const iconOriginalWidth = 44;
    const scaledWidth = iconOriginalWidth * scale;
    
    // Center horizontal spacing
    const totalContentWidth = count * scaledWidth;
    const startX = (width - totalContentWidth) / 2;

    let svgHtml = `<svg class="user-icon-svg" viewBox="0 0 ${width} ${height}">`;

    for (let i = 0; i < count; i++) {
        const xPos = startX + (i * scaledWidth);
        const yPos = (height / 2) - (48 * scale / 2); // Center vertically based on icon height (approx 48)

        svgHtml += `
        <g transform="translate(${xPos}, ${yPos}) scale(${scale})">
            <circle class="user-icon-bg" cx="24" cy="16" r="12" />
            <path class="user-icon-path" d="M24 32C12.95 32 4 37.37 4 44V48H44V44C44 37.37 35.05 32 24 32Z" />
            <circle class="user-icon-path" cx="24" cy="16" r="8" />
        </g>`;
    }

    svgHtml += `</svg>`;
    container.innerHTML = svgHtml;
}
