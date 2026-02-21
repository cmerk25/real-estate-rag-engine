/**
 * Real Estate Assistant - Frontend Application
 * ChatGPT-style conversational UI
 */

// ==================== Configuration ====================
const API_URL = window.location.origin + '/api';

// ==================== Helper Functions ====================
/**
 * Format price with proper currency symbol
 * @param {number} price - The price value
 * @param {string} currency - Currency code: 'USD' or 'DOP'
 * @returns {string} Formatted price string
 */
function formatPrice(price, currency = 'USD') {
    if (!price || price <= 0) return 'Price on request';

    if (currency === 'DOP' || currency === 'RD$') {
        // Dominican Peso - use RD$ prefix
        return `RD$ ${price.toLocaleString('en-US', { maximumFractionDigits: 0 })}`;
    } else {
        // USD (default)
        return price.toLocaleString('en-US', {
            style: 'currency',
            currency: 'USD',
            maximumFractionDigits: 0
        });
    }
}

// ==================== State ====================
let sessionId = localStorage.getItem('chatSessionId') || null;
let isProcessing = false;

// ==================== DOM Elements ====================
const messagesContainer = document.getElementById('chat-messages');
const messageInput = document.getElementById('message-input');
const sendButton = document.getElementById('send-button');
const clearButton = document.getElementById('clear-chat');
const propertyModal = document.getElementById('property-modal');
const propertyDetails = document.getElementById('property-details');

// ==================== Initialize ====================
document.addEventListener('DOMContentLoaded', () => {
    // Focus input
    messageInput.focus();

    // Enable/disable send button based on input
    messageInput.addEventListener('input', () => {
        sendButton.disabled = !messageInput.value.trim() || isProcessing;
    });

    // Send on Enter (but not Shift+Enter)
    messageInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    // Send button click
    sendButton.addEventListener('click', sendMessage);

    // Clear chat
    clearButton.addEventListener('click', clearChat);

    // Modal close handlers
    document.querySelector('.modal-close').addEventListener('click', closeModal);
    document.querySelector('.modal-overlay').addEventListener('click', closeModal);

    // Close modal on Escape
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && !propertyModal.classList.contains('hidden')) {
            closeModal();
        }
    });
});

// ==================== Chat Functions ====================
async function sendMessage() {
    const message = messageInput.value.trim();
    if (!message || isProcessing) return;

    // Set processing state
    isProcessing = true;
    sendButton.disabled = true;
    messageInput.disabled = true;

    // Add user message to chat
    addMessage(message, 'user');
    messageInput.value = '';

    // Show loading indicator
    const loadingId = showLoading();

    try {
        const response = await fetch(`${API_URL}/chat`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                message: message,
                session_id: sessionId
            })
        });

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        const data = await response.json();

        // Store session ID
        sessionId = data.session_id;
        localStorage.setItem('chatSessionId', sessionId);

        // Remove loading
        removeLoading(loadingId);

        // Add assistant response with properties and statistics
        addMessage(data.response, 'assistant', {
            properties: data.properties,
            queryType: data.query_type,
            totalResults: data.total_results,
            latencyMs: data.latency_ms,
            statistics: data.statistics
        });

    } catch (error) {
        console.error('Error:', error);
        removeLoading(loadingId);
        addMessage(
            'Lo siento, hubo un error procesando tu solicitud. Por favor intenta de nuevo.',
            'assistant'
        );
    }

    // Reset processing state
    isProcessing = false;
    messageInput.disabled = false;
    sendButton.disabled = !messageInput.value.trim();
    messageInput.focus();
}

function addMessage(content, role, extras = {}) {
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${role}`;

    // Avatar
    const avatar = document.createElement('div');
    avatar.className = 'avatar';
    avatar.textContent = role === 'user' ? '👤' : '🤖';

    // Message content
    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';

    // Main text
    const textP = document.createElement('p');
    textP.textContent = content;
    contentDiv.appendChild(textP);

    // Add property cards if present
    if (extras.properties && extras.properties.length > 0) {
        const cardsContainer = document.createElement('div');
        cardsContainer.className = 'property-cards';

        extras.properties.forEach(prop => {
            const card = createPropertyCard(prop);
            cardsContainer.appendChild(card);
        });

        contentDiv.appendChild(cardsContainer);
    }

    // Add search info and statistics if present
    if (extras.queryType || extras.statistics) {
        const infoDiv = document.createElement('div');
        infoDiv.className = 'search-info';

        // Query type badge
        if (extras.queryType) {
            const badge = document.createElement('span');
            badge.className = `search-badge ${extras.queryType}`;
            badge.textContent = extras.queryType;
            infoDiv.appendChild(badge);
        }

        // Results count
        const countSpan = document.createElement('span');
        countSpan.textContent = `${extras.totalResults} results`;
        infoDiv.appendChild(countSpan);

        // Statistics: average price
        if (extras.statistics && extras.statistics.avg_price) {
            const avgSpan = document.createElement('span');
            const avgFormatted = extras.statistics.avg_price.toLocaleString('en-US', {
                style: 'currency',
                currency: 'USD',
                maximumFractionDigits: 0
            });
            avgSpan.textContent = `Avg: ${avgFormatted}`;
            avgSpan.className = 'stat-highlight';
            infoDiv.appendChild(avgSpan);
        }

        // Statistics: price range
        if (extras.statistics && extras.statistics.min_price && extras.statistics.max_price) {
            const rangeSpan = document.createElement('span');
            const minFormatted = extras.statistics.min_price.toLocaleString('en-US', {
                style: 'currency',
                currency: 'USD',
                maximumFractionDigits: 0
            });
            const maxFormatted = extras.statistics.max_price.toLocaleString('en-US', {
                style: 'currency',
                currency: 'USD',
                maximumFractionDigits: 0
            });
            rangeSpan.textContent = `${minFormatted} - ${maxFormatted}`;
            infoDiv.appendChild(rangeSpan);
        }

        // Latency
        if (extras.latencyMs) {
            const timeSpan = document.createElement('span');
            timeSpan.textContent = `${Math.round(extras.latencyMs)}ms`;
            infoDiv.appendChild(timeSpan);
        }

        contentDiv.appendChild(infoDiv);
    }

    messageDiv.appendChild(avatar);
    messageDiv.appendChild(contentDiv);

    messagesContainer.appendChild(messageDiv);
    scrollToBottom();
}

function createPropertyCard(prop) {
    const card = document.createElement('div');
    card.className = 'property-card';
    card.onclick = () => showPropertyDetails(prop.id);

    // Title
    const title = document.createElement('div');
    title.className = 'title';
    title.textContent = prop.title || 'Property';
    card.appendChild(title);

    // Price
    const price = document.createElement('div');
    price.className = 'price';
    price.textContent = formatPrice(prop.price, prop.price_currency);
    card.appendChild(price);

    // Details
    const details = document.createElement('div');
    details.className = 'details';

    // Location
    const location = [prop.sector, prop.city].filter(Boolean).join(', ');
    if (location) {
        const locSpan = document.createElement('span');
        locSpan.innerHTML = `📍 ${escapeHtml(location)}`;
        details.appendChild(locSpan);
    }

    // Bedrooms
    if (prop.bedrooms) {
        const bedSpan = document.createElement('span');
        bedSpan.innerHTML = `🛏️ ${prop.bedrooms}`;
        details.appendChild(bedSpan);
    }

    // Bathrooms (handles decimals like 3.5 = 3 full + 1 half)
    if (prop.bathrooms) {
        const bathSpan = document.createElement('span');
        const fullBaths = Math.floor(prop.bathrooms);
        const hasHalf = prop.bathrooms % 1 !== 0;
        let bathText = fullBaths > 0 ? `${fullBaths}` : '';
        if (hasHalf) {
            bathText += bathText ? ' + 1 half' : '1 half';
        }
        bathSpan.innerHTML = `🚿 ${bathText}`;
        details.appendChild(bathSpan);
    }

    card.appendChild(details);
    return card;
}

// ==================== Loading Indicator ====================
function showLoading() {
    const id = 'loading-' + Date.now();
    const loadingDiv = document.createElement('div');
    loadingDiv.id = id;
    loadingDiv.className = 'message assistant';

    const avatar = document.createElement('div');
    avatar.className = 'avatar';
    avatar.textContent = '🤖';

    const loading = document.createElement('div');
    loading.className = 'loading';
    loading.innerHTML = '<span></span><span></span><span></span>';

    loadingDiv.appendChild(avatar);
    loadingDiv.appendChild(loading);

    messagesContainer.appendChild(loadingDiv);
    scrollToBottom();

    return id;
}

function removeLoading(id) {
    const loading = document.getElementById(id);
    if (loading) {
        loading.remove();
    }
}

// ==================== Property Details Modal ====================
async function showPropertyDetails(propertyId) {
    try {
        const response = await fetch(`${API_URL}/properties/${propertyId}`);

        if (!response.ok) {
            throw new Error('Property not found');
        }

        const prop = await response.json();

        // Build detail HTML
        let html = `<h2>${escapeHtml(prop.title)}</h2>`;

        // Price
        if (prop.price) {
            html += `<div class="detail-price">${formatPrice(prop.price, prop.price_currency)}</div>`;
        }

        // Location
        const location = [prop.address, prop.sector, prop.city, prop.province]
            .filter(Boolean)
            .join(', ');
        if (location) {
            html += `<div class="detail-section">
                <div class="detail-row">
                    <span>📍 ${escapeHtml(location)}</span>
                </div>
            </div>`;
        }

        // Features
        html += '<div class="detail-section"><div class="detail-row">';
        if (prop.bedrooms) html += `<span>🛏️ ${prop.bedrooms} beds</span>`;
        if (prop.bathrooms) {
            const fullBaths = Math.floor(prop.bathrooms);
            const hasHalf = prop.bathrooms % 1 !== 0;
            let bathText = fullBaths > 0 ? `${fullBaths} baths` : '';
            if (hasHalf) {
                bathText += bathText ? ' + 1 half' : '1 half bath';
            }
            html += `<span>🚿 ${bathText}</span>`;
        }
        if (prop.parking_spots) html += `<span>🚗 ${prop.parking_spots} parking</span>`;
        if (prop.construction_size) html += `<span>📐 ${prop.construction_size} m²</span>`;
        html += '</div></div>';

        // Type & Status
        html += '<div class="detail-section"><div class="detail-row">';
        if (prop.property_type) html += `<span>🏠 ${prop.property_type}</span>`;
        if (prop.listing_type) html += `<span>📋 ${prop.listing_type}</span>`;
        if (prop.condition) html += `<span>✨ ${prop.condition}</span>`;
        html += '</div></div>';

        // Description
        if (prop.description) {
            const desc = prop.description.length > 500
                ? prop.description.substring(0, 500) + '...'
                : prop.description;
            html += `<div class="description">${escapeHtml(desc)}</div>`;
        }

        // Agent
        if (prop.agent_name) {
            html += `<div class="detail-section">
                <div class="detail-row">
                    <span>👤 ${escapeHtml(prop.agent_name)}</span>
                    ${prop.agent_phone ? `<span>📞 ${escapeHtml(prop.agent_phone)}</span>` : ''}
                </div>
            </div>`;
        }

        // Link to original
        if (prop.source_url) {
            html += `<a href="${escapeHtml(prop.source_url)}" target="_blank" rel="noopener" class="view-link">
                View Original Listing →
            </a>`;
        }

        propertyDetails.innerHTML = html;
        propertyModal.classList.remove('hidden');

    } catch (error) {
        console.error('Error loading property:', error);
        alert('Could not load property details');
    }
}

function closeModal() {
    propertyModal.classList.add('hidden');
}

// ==================== Utility Functions ====================
function clearChat() {
    // Clear session
    if (sessionId) {
        fetch(`${API_URL}/chat/history/${sessionId}`, { method: 'DELETE' })
            .catch(e => console.log('Clear history error:', e));
    }

    sessionId = null;
    localStorage.removeItem('chatSessionId');

    // Reset UI
    messagesContainer.innerHTML = '';

    // Add welcome message back
    const welcomeHtml = `
        <div class="message assistant">
            <div class="avatar">🤖</div>
            <div class="message-content">
                <p>¡Hola! I can help you find properties in Dominican Republic. Try asking:</p>
                <ul>
                    <li>"Apartamentos en Piantini de 2 habitaciones"</li>
                    <li>"Modern apartment with ocean views"</li>
                    <li>"Casas en Santiago menos de $200,000"</li>
                    <li>"Luxury villa with pool in Punta Cana"</li>
                </ul>
                <p class="tip">💡 I understand Spanish and English!</p>
            </div>
        </div>
    `;
    messagesContainer.innerHTML = welcomeHtml;

    messageInput.focus();
}

function scrollToBottom() {
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
