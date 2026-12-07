let orbitMap = null;
let orbitMarkers = null;
const markerByName = new Map();

function initOrbitMap() {
  const mapEl = document.querySelector("#orbit-map");
  if (!mapEl || typeof L === "undefined" || orbitMap) return;

  orbitMap = L.map("orbit-map").setView([33.8704, -117.9242], 13);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors"
  }).addTo(orbitMap);
  orbitMarkers = L.layerGroup().addTo(orbitMap);
}

async function syncMapPins() {
  initOrbitMap();
  if (!orbitMap || !orbitMarkers) return;

  try {
    // script.js sets window.orbitVisiblePlaces to whatever the list is showing
    // (search + All Places / Bookmarks tab), so the pins match the list.
    let visible = window.orbitVisiblePlaces;
    if (!Array.isArray(visible)) {
      const res = await fetch("/api/locations", { credentials: "same-origin" });
      if (!res.ok) return;
      const allPlaces = await res.json();

      const searchEl = document.querySelector("#search");
      const query = (searchEl ? searchEl.value : "").toLowerCase();
      visible = allPlaces.filter((p) =>
        (p.name || "").toLowerCase().includes(query) ||
        (p.category || "").toLowerCase().includes(query)
      );
    }

    orbitMarkers.clearLayers();
    markerByName.clear();
    const bounds = [];

    visible.forEach((place) => {
      const lat = Number(place.latitude);
      const lon = Number(place.longitude);
      if (!Number.isFinite(lat) || !Number.isFinite(lon)) return;

      const marker = L.marker([lat, lon]).addTo(orbitMarkers);
      const popup = document.createElement("div");

      const title = document.createElement("strong");
      title.textContent = place.name || "Unnamed Place";
      popup.append(title);

      if (place.category) {
        const cat = document.createElement("div");
        cat.textContent = place.category;
        popup.append(cat);
      }

      if (place.address) {
        const addr = document.createElement("small");
        addr.textContent = place.address;
        popup.append(addr);
      }

      marker.bindPopup(popup);
      if (place.name) {
        markerByName.set(place.name.trim().toLowerCase(), { marker, lat, lon });
      }
      bounds.push([lat, lon]);
    });

    if (bounds.length === 1) {
      orbitMap.setView(bounds[0], 15);
    } else if (bounds.length > 1) {
      orbitMap.fitBounds(bounds, { padding: [35, 35], maxZoom: 15 });
    }
  } catch (err) {
    console.log("Map sync skipped:", err);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  syncMapPins();

  const placeList = document.querySelector("#place-list");
  if (placeList) {
    new MutationObserver(() => syncMapPins()).observe(placeList, { childList: true });

    placeList.addEventListener("click", (event) => {
      // clicking the card's buttons or using its reviews shouldn't move the map
      if (event.target.closest("button, .reviews-panel")) return;
      const card = event.target.closest(".place-card");
      if (!card || !orbitMap) return;
      const heading = card.querySelector("h3");
      if (!heading) return;
      const entry = markerByName.get(heading.textContent.trim().toLowerCase());
      if (entry) {
        orbitMap.flyTo([entry.lat, entry.lon], 15);
        entry.marker.openPopup();
      }
    });
  }
});
