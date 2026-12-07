// will keep can remove it if we don't need it but will show only when the server can't be reached so it's not empty
const samplePlaces = [
  {
    name: "Hillcrest Park",
    category: "Outdoors",
    rating: 4.8,
    description: "A local park for walking, photography, and community meetups."
  },
  {
    name: "Half Off Books",
    category: "Books",
    rating: 4.6,
    description: "A bookstore with book clubs, readings, and quiet spaces."
  },
  {
    name: "Fullerton Community Center",
    category: "Community",
    rating: 4.7,
    description: "A community space offering classes, clubs, and events."
  }
];

// holds whatever is currently shown in the list from the server or the samples
let places = [];

// true when someone is logged in, and which places they bookmarked
let currentUser = false;
// the logged in user's id, used to only show Delete on events they hosted
let currentUserId = "";
let bookmarkedIds = new Set();

// which tab is open in the explore section: "all" or "bookmarks"
let activeTab = "all";

// list of events from the backend GET /api/events
let events = [];

const placeList = document.querySelector("#place-list");
const searchInput = document.querySelector("#search");
const addSection = document.querySelector("#add-section");
const placeForm = document.querySelector("#place-form");
const placeFormMessage = document.querySelector("#place-form-message");
const placeSubmitButton = placeForm.querySelector('button[type="submit"]');
const exploreSubtitle = document.querySelector("#explore-subtitle");
const showFormButton = document.querySelector("#show-form-button");

const eventList = document.querySelector("#event-list");
const eventsSubtitle = document.querySelector("#events-subtitle");
const addEventSection = document.querySelector("#add-event-section");
const eventForm = document.querySelector("#event-form");
const eventFormMessage = document.querySelector("#event-form-message");
const eventSubmitButton = eventForm.querySelector('button[type="submit"]');
const eventLocationSelect = document.querySelector("#event-location");
const showEventFormButton = document.querySelector("#show-event-form-button");


// sends logged out users to the login page
function requireLogin() {
  if (currentUser) return true;
  window.location.href = "/login";
  return false;
}


// builds one place card
function createPlaceCard(place) {
  const card = document.createElement("article");
  card.className = "place-card";
  if (place.id) card.dataset.id = place.id;

  // top row: category tag on the left, rating on the right
  const top = document.createElement("div");
  top.className = "place-card-top";

  const category = document.createElement("span");
  category.className = "chip";
  category.textContent = place.category;
  top.append(category);

  // places from the server don't have ratings yet
  if (place.rating != null) {
    const rating = document.createElement("span");
    rating.className = "rating";
    rating.textContent = `★ ${place.rating}`;
    top.append(rating);
  }

  const title = document.createElement("h3");
  title.textContent = place.name;

  card.append(top, title);

  if (place.address) {
    const address = document.createElement("p");
    address.className = "place-address";
    address.textContent = place.address;
    card.append(address);
  }

  if (place.description) {
    const description = document.createElement("p");
    description.textContent = place.description;
    card.append(description);
  }

  // bookmark + reviews buttons (sample places have no id, so they don't get these)
  if (place.id) {
    const actions = document.createElement("div");
    actions.className = "card-actions";

    const isSaved = bookmarkedIds.has(place.id);
    const bookmarkButton = document.createElement("button");
    bookmarkButton.type = "button";
    bookmarkButton.className = isSaved ? "small-button saved" : "small-button secondary";
    bookmarkButton.textContent = isSaved ? "★ Bookmarked" : "☆ Bookmark";
    bookmarkButton.setAttribute("aria-pressed", String(isSaved));
    bookmarkButton.addEventListener("click", () => toggleBookmark(place.id));

    // opens / closes the reviews under the card
    const reviewsButton = document.createElement("button");
    reviewsButton.type = "button";
    reviewsButton.className = "small-button secondary";
    reviewsButton.textContent = openReviews.has(place.id) ? "Hide Reviews" : "Reviews";
    reviewsButton.setAttribute("aria-expanded", String(openReviews.has(place.id)));
    reviewsButton.addEventListener("click", () => {
      if (openReviews.has(place.id)) {
        openReviews.delete(place.id);
        card.querySelector(".reviews-panel").remove();
        reviewsButton.textContent = "Reviews";
      } else {
        openReviews.add(place.id);
        card.append(createReviewsPanel(place.id));
        reviewsButton.textContent = "Hide Reviews";
      }
      reviewsButton.setAttribute("aria-expanded", String(openReviews.has(place.id)));
    });

    actions.append(bookmarkButton, reviewsButton);
    card.append(actions);

    // keep the reviews open if the list gets redrawn (search, bookmark, tabs)
    if (openReviews.has(place.id)) {
      card.append(createReviewsPanel(place.id));
    }
  }

  return card;
}

function showEmptyState(text) {
  const empty = document.createElement("p");
  empty.className = "empty-state";
  empty.textContent = text;
  window.orbitVisiblePlaces = [];
  placeList.replaceChildren(empty);
}

function displayPlaces(searchText = "") {
  const query = searchText.toLowerCase();

  // bookmarks tab only shows the places the user saved
  const source = activeTab === "bookmarks"
    ? places.filter((place) => bookmarkedIds.has(place.id))
    : places;

  const matches = source.filter((place) =>
    (place.name || "").toLowerCase().includes(query) ||
    (place.category || "").toLowerCase().includes(query)
  );

  if (activeTab === "bookmarks" && !currentUser) {
    showEmptyState("Log in to see your bookmarked places.");
    return;
  }

  if (source.length === 0) {
    showEmptyState(activeTab === "bookmarks"
      ? "You haven't bookmarked any places yet."
      : "No places yet. Be the first to add one!");
    return;
  }

  if (matches.length === 0) {
    showEmptyState("No locations found.");
    return;
  }

  // map.js reads this so the pins match the list
  window.orbitVisiblePlaces = matches;
  placeList.replaceChildren(...matches.map(createPlaceCard));
}

//list of places from the backend GET /api/locations
async function loadPlaces() {
  try {
    const response = await fetch("/api/locations", { credentials: "same-origin" });
    if (!response.ok) throw new Error(`Server responded with ${response.status}`);

    places = await response.json();
    exploreSubtitle.textContent = "Places shared by the Orbit community";
  } catch (error) {
    console.log("Could not load places from the server:", error);
    places = samplePlaces;
    exploreSubtitle.textContent = "Couldn't reach the server, so these are sample places";
  }

  displayPlaces(searchInput.value);
  fillEventLocationOptions();
}

// list of the logged in user's bookmarks from GET /api/bookmarks
// (the backend sends back the bookmarked places, we only need their ids)
async function loadBookmarks() {
  if (!currentUser) return;
  try {
    const response = await fetch("/api/bookmarks", { credentials: "same-origin" });
    if (!response.ok) return;
    const bookmarkedPlaces = await response.json();
    bookmarkedIds = new Set(bookmarkedPlaces.map((place) => place.id));
  } catch (error) {
    console.log("Could not load bookmarks:", error);
  }
}

// adds or removes a bookmark PUT/DELETE /api/locations/<id>/bookmark
async function toggleBookmark(placeId) {
  if (!requireLogin()) return;

  const isSaved = bookmarkedIds.has(placeId);
  try {
    const response = await fetch(`/api/locations/${encodeURIComponent(placeId)}/bookmark`, {
      method: isSaved ? "DELETE" : "PUT",
      credentials: "same-origin"
    });
    if (!response.ok) throw new Error(`Server responded with ${response.status}`);

    if (isSaved) {
      bookmarkedIds.delete(placeId);
    } else {
      bookmarkedIds.add(placeId);
    }
    displayPlaces(searchInput.value);
  } catch (error) {
    console.log("Could not update bookmark:", error);
  }
}

// reviews are in reviews.js

searchInput.addEventListener("input", () => displayPlaces(searchInput.value));

// switching between the All Places and Bookmarks tabs
document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    activeTab = tab.dataset.tab;
    document.querySelectorAll(".tab").forEach((t) => {
      const selected = t === tab;
      t.classList.toggle("active", selected);
      t.setAttribute("aria-selected", String(selected));
    });
    displayPlaces(searchInput.value);
  });
});

// only logged in users can add a place
showFormButton.addEventListener("click", () => {
  if (!requireLogin()) return;
  placeFormMessage.textContent = "";
  addSection.hidden = false;
  addSection.scrollIntoView({ behavior: "smooth" });
});

document.querySelector("#cancel-button").addEventListener("click", () => {
  placeForm.reset();
  placeFormMessage.textContent = "";
  addSection.hidden = true;
});

// sends the new place to the backend POST /api/locations after reloads the list
placeForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const newPlace = {
    name: document.querySelector("#place-name").value.trim(),
    category: document.querySelector("#place-category").value,
    address: document.querySelector("#place-address").value.trim(),
    description: document.querySelector("#place-description").value.trim()
  };

  placeFormMessage.textContent = "Saving...";
  placeSubmitButton.disabled = true;

  try {
    const response = await fetch("/api/locations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify(newPlace)
    });

    if (!response.ok) {
      const result = await response.json().catch(() => ({}));
      placeFormMessage.textContent = result.error || result.message ||
        "The place could not be saved. Please try again.";
      return;
    }

    placeForm.reset();
    placeFormMessage.textContent = "";
    addSection.hidden = true;
    await loadPlaces();
    document.querySelector("#explore").scrollIntoView({ behavior: "smooth" });
  } catch (error) {
    placeFormMessage.textContent = "Could not reach the server. Please try again.";
  } finally {
    placeSubmitButton.disabled = false;
  }
});


// =====================================
// Events + RSVPs
// =====================================

// turns "2026-12-05 18:30" into something readable
function formatEventTime(value) {
  const date = new Date(String(value).replace(" ", "T"));
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString(undefined, {
    weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit"
  });
}

// builds one event card
function createEventCard(item) {
  const card = document.createElement("article");
  card.className = "event-card";
  card.dataset.id = item.id;

  const top = document.createElement("div");
  top.className = "place-card-top";

  const when = document.createElement("span");
  when.className = "chip chip-accent";
  when.textContent = formatEventTime(item.start_time);
  top.append(when);

  const going = document.createElement("span");
  going.className = "going-count";
  going.textContent = `${item.going_count} going`;
  top.append(going);

  const title = document.createElement("h3");
  title.textContent = item.title;

  const where = document.createElement("p");
  where.className = "place-address";
  // the backend only sends the place id, so look up the place name from the places list
  const place = places.find((p) => p.id === item.location_id);
  where.textContent = `at ${place ? place.name : "Unknown place"}`;

  card.append(top, title, where);

  if (item.description) {
    const description = document.createElement("p");
    description.textContent = item.description;
    card.append(description);
  }

  if (item.host_name) {
    const host = document.createElement("p");
    host.className = "event-host";
    host.textContent = `Hosted by ${item.host_name}`;
    card.append(host);
  }

  const actions = document.createElement("div");
  actions.className = "card-actions";

  const rsvpButton = document.createElement("button");
  rsvpButton.type = "button";
  rsvpButton.className = item.going ? "small-button saved" : "small-button";
  rsvpButton.textContent = item.going ? "✓ Going" : "RSVP";
  rsvpButton.setAttribute("aria-pressed", String(Boolean(item.going)));
  rsvpButton.addEventListener("click", () => toggleRsvp(item));

  actions.append(rsvpButton);

  // only the person who hosted the event can delete it
  if (currentUserId && String(item.host_id) === currentUserId) {
    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "small-button danger";
    deleteButton.textContent = "Delete";
    deleteButton.addEventListener("click", () => deleteEvent(item));
    actions.append(deleteButton);
  }

  card.append(actions);

  return card;
}

function displayEvents() {
  eventList.replaceChildren(...events.map(createEventCard));
}

// list of events from the backend GET /api/events
async function loadEvents() {
  try {
    const response = await fetch("/api/events", { credentials: "same-origin" });
    if (!response.ok) throw new Error(`Server responded with ${response.status}`);

    events = await response.json();
    eventsSubtitle.textContent = "Meet people at places near you";
  } catch (error) {
    console.log("Could not load events from the server:", error);
    events = [];
    eventsSubtitle.textContent = "Couldn't reach the server to load events";
  }

  displayEvents();
}

// deletes an event DELETE /api/events/<id> (the backend only allows the host)
async function deleteEvent(item) {
  if (!window.confirm(`Delete "${item.title}"? This can't be undone.`)) return;

  try {
    const response = await fetch(`/api/events/${encodeURIComponent(item.id)}`, {
      method: "DELETE",
      credentials: "same-origin"
    });
    if (!response.ok) throw new Error(`Server responded with ${response.status}`);

    await loadEvents();
  } catch (error) {
    console.log("Could not delete event:", error);
  }
}

// RSVP or cancel PUT/DELETE /api/events/<id>/rsvp
async function toggleRsvp(item) {
  if (!requireLogin()) return;

  try {
    const response = await fetch(`/api/events/${encodeURIComponent(item.id)}/rsvp`, {
      method: item.going ? "DELETE" : "PUT",
      credentials: "same-origin"
    });
    if (!response.ok) throw new Error(`Server responded with ${response.status}`);

    await loadEvents();
  } catch (error) {
    console.log("Could not update RSVP:", error);
  }
}

// fills the "Place" dropdown in the event form with places from the server
function fillEventLocationOptions() {
  const options = places
    .filter((place) => place.id)
    .map((place) => {
      const option = document.createElement("option");
      option.value = place.id;
      option.textContent = place.name;
      return option;
    });

  const placeholder = document.createElement("option");
  placeholder.value = "";
  placeholder.textContent = "Select a place";
  eventLocationSelect.replaceChildren(placeholder, ...options);
}

// only logged in users can host an event
showEventFormButton.addEventListener("click", () => {
  if (!requireLogin()) return;
  eventFormMessage.textContent = "";
  addEventSection.hidden = false;
  addEventSection.scrollIntoView({ behavior: "smooth" });
});

document.querySelector("#cancel-event-button").addEventListener("click", () => {
  eventForm.reset();
  eventFormMessage.textContent = "";
  addEventSection.hidden = true;
});

// sends the new event to the backend POST /api/events after reloads the list
eventForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const newEvent = {
    title: document.querySelector("#event-title").value.trim(),
    location_id: eventLocationSelect.value,
    start_time: document.querySelector("#event-start").value,
    // the backend wants null (not an empty string) when there is no end time
    end_time: document.querySelector("#event-end").value || null,
    description: document.querySelector("#event-description").value.trim()
  };

  if (newEvent.end_time && newEvent.end_time <= newEvent.start_time) {
    eventFormMessage.textContent = "The end time must be after the start time.";
    return;
  }

  eventFormMessage.textContent = "Saving...";
  eventSubmitButton.disabled = true;

  try {
    const response = await fetch("/api/events", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify(newEvent)
    });

    if (!response.ok) {
      const result = await response.json().catch(() => ({}));
      eventFormMessage.textContent = result.error || result.message ||
        "The event could not be saved. Please try again.";
      return;
    }

    eventForm.reset();
    eventFormMessage.textContent = "";
    addEventSection.hidden = true;
    await loadEvents();
    document.querySelector("#events").scrollIntoView({ behavior: "smooth" });
  } catch (error) {
    eventFormMessage.textContent = "Could not reach the server. Please try again.";
  } finally {
    eventSubmitButton.disabled = false;
  }
});


// The Login/Register links or the greeting + Log Out button are drawn by Flask in index.html.
// Here we only read if someone is logged in (data-logged-in on <body>).
function displayAuthenticationStatus() {
  currentUser = document.body.dataset.loggedIn === "true";
  currentUserId = document.body.dataset.userId || "";

  if (!currentUser) {
    // logged out users see that they need to log in to add a place / host an event
    showFormButton.textContent = "Log In to Add a Place";
    showEventFormButton.textContent = "Log In to Host an Event";
  }
}

// check who is logged in first, so bookmarks and RSVPs show correctly
async function init() {
  displayAuthenticationStatus();
  await loadBookmarks();
  await loadPlaces();
  await loadEvents();
}

init();
