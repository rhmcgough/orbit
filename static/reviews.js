// reviews.js
// Reviews under each place card: read, write, edit, and delete your own review.
// Loaded before script.js in index.html. Uses currentUser / currentUserId from script.js.

// =====================================
// Reviews
//
// GET    /api/locations/<id>/reviews  list a place's reviews
// POST   /api/locations/<id>/reviews  write a review (one per user per place)
// PATCH  /api/reviews/<id>            edit your review
// DELETE /api/reviews/<id>            delete your review
// =====================================

// which places have their reviews open
const openReviews = new Set();

// turns 4 into "★★★★☆"
function starText(rating) {
  return "★".repeat(rating) + "☆".repeat(5 - rating);
}

// the review area under a place card, it fills itself in once the reviews load
function createReviewsPanel(placeId) {
  const panel = document.createElement("div");
  panel.className = "reviews-panel";
  loadReviews(placeId, panel);
  return panel;
}

function reviewNote(text) {
  const note = document.createElement("p");
  note.className = "review-note";
  note.textContent = text;
  return note;
}

async function loadReviews(placeId, panel) {
  panel.replaceChildren(reviewNote("Loading reviews..."));
  try {
    const response = await fetch(`/api/locations/${encodeURIComponent(placeId)}/reviews`, { credentials: "same-origin" });
    if (!response.ok) throw new Error(`Server responded with ${response.status}`);
    const reviews = await response.json();
    renderReviews(placeId, panel, reviews, null);
  } catch (error) {
    console.log("Could not load reviews:", error);
    panel.replaceChildren(reviewNote("Could not load reviews."));
  }
}

// draws the average, every review, and the form to write one
// editingId is the review being edited (it shows as a form instead)
function renderReviews(placeId, panel, reviews, editingId) {
  const parts = [];

  const summary = document.createElement("p");
  summary.className = "review-summary";
  if (reviews.length === 0) {
    summary.textContent = "No reviews yet.";
  } else {
    const average = reviews.reduce((sum, review) => sum + review.rating, 0) / reviews.length;
    summary.textContent = `★ ${average.toFixed(1)} · ${reviews.length} review${reviews.length === 1 ? "" : "s"}`;
  }
  parts.push(summary);

  reviews.forEach((review) => {
    if (review.id === editingId) {
      parts.push(createReviewForm(placeId, panel, reviews, review));
    } else {
      parts.push(createReviewItem(placeId, panel, reviews, review));
    }
  });

  // each user can only review a place once, so hide the form if they already did
  const myReview = reviews.find((review) => currentUserId && String(review.user_id) === currentUserId);

  if (!currentUser) {
    const note = reviewNote("");
    const loginLink = document.createElement("a");
    loginLink.href = "/login";
    loginLink.textContent = "Log in";
    note.append(loginLink, " to write a review.");
    parts.push(note);
  } else if (!myReview) {
    parts.push(createReviewForm(placeId, panel, reviews, null));
  }

  panel.replaceChildren(...parts);
}

// builds one review
function createReviewItem(placeId, panel, reviews, review) {
  const item = document.createElement("div");
  item.className = "review";

  const top = document.createElement("div");
  top.className = "review-top";

  const name = document.createElement("strong");
  name.textContent = review.display_name;

  const stars = document.createElement("span");
  stars.className = "review-stars";
  stars.textContent = starText(review.rating);
  stars.setAttribute("aria-label", `${review.rating} out of 5 stars`);

  const date = document.createElement("small");
  date.className = "review-date";
  // the database saves the time in UTC as "YYYY-MM-DD HH:MM:SS"
  const created = new Date(String(review.created_at).replace(" ", "T") + "Z");
  date.textContent = Number.isNaN(created.getTime()) ? "" : created.toLocaleDateString();

  top.append(name, stars, date);
  item.append(top);

  if (review.body) {
    const body = document.createElement("p");
    body.textContent = review.body;
    item.append(body);
  }

  // only the person who wrote the review can edit or delete it
  if (currentUserId && String(review.user_id) === currentUserId) {
    const actions = document.createElement("div");
    actions.className = "card-actions";

    const editButton = document.createElement("button");
    editButton.type = "button";
    editButton.className = "small-button secondary";
    editButton.textContent = "Edit";
    editButton.addEventListener("click", () => renderReviews(placeId, panel, reviews, review.id));

    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "small-button danger";
    deleteButton.textContent = "Delete";
    deleteButton.addEventListener("click", () => deleteReview(placeId, panel, review.id));

    actions.append(editButton, deleteButton);
    item.append(actions);
  }

  return item;
}

// the form to write a new review, or edit yours (when `existing` is given)
function createReviewForm(placeId, panel, reviews, existing) {
  const form = document.createElement("form");
  form.className = "review-form";

  const heading = document.createElement("strong");
  heading.textContent = existing ? "Edit your review" : "Write a review";

  // 5 clickable stars
  let rating = existing ? existing.rating : 0;
  const picker = document.createElement("div");
  picker.className = "star-picker";
  picker.setAttribute("role", "radiogroup");
  picker.setAttribute("aria-label", "Rating");

  const starButtons = [1, 2, 3, 4, 5].map((value) => {
    const star = document.createElement("button");
    star.type = "button";
    star.className = "star";
    star.textContent = "★";
    star.setAttribute("role", "radio");
    star.setAttribute("aria-label", `${value} star${value === 1 ? "" : "s"}`);
    star.addEventListener("click", () => {
      rating = value;
      updateStars();
    });
    return star;
  });

  function updateStars() {
    starButtons.forEach((star, index) => {
      star.classList.toggle("active", index < rating);
      star.setAttribute("aria-checked", String(index + 1 === rating));
    });
  }
  updateStars();
  picker.append(...starButtons);

  const body = document.createElement("textarea");
  body.rows = 3;
  body.placeholder = "What did you think? (optional)";
  body.setAttribute("aria-label", "Review");
  body.value = existing && existing.body ? existing.body : "";

  const message = document.createElement("p");
  message.className = "form-message";
  message.setAttribute("role", "alert");

  const buttons = document.createElement("div");
  buttons.className = "card-actions";

  const submitButton = document.createElement("button");
  submitButton.type = "submit";
  submitButton.className = "small-button";
  submitButton.textContent = existing ? "Save" : "Post Review";
  buttons.append(submitButton);

  if (existing) {
    const cancelButton = document.createElement("button");
    cancelButton.type = "button";
    cancelButton.className = "small-button secondary";
    cancelButton.textContent = "Cancel";
    cancelButton.addEventListener("click", () => renderReviews(placeId, panel, reviews, null));
    buttons.append(cancelButton);
  }

  form.append(heading, picker, body, message, buttons);

  // POST a new review or PATCH your existing one, then reload the reviews
  form.addEventListener("submit", async (event) => {
    event.preventDefault();

    if (!rating) {
      message.textContent = "Please pick a star rating.";
      return;
    }

    message.textContent = "Saving...";
    submitButton.disabled = true;

    const url = existing
      ? `/api/reviews/${encodeURIComponent(existing.id)}`
      : `/api/locations/${encodeURIComponent(placeId)}/reviews`;

    try {
      const response = await fetch(url, {
        method: existing ? "PATCH" : "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "same-origin",
        body: JSON.stringify({ rating, body: body.value.trim() || null })
      });

      if (!response.ok) {
        const result = await response.json().catch(() => ({}));
        message.textContent = result.error || "The review could not be saved. Please try again.";
        return;
      }

      await loadReviews(placeId, panel);
    } catch (error) {
      message.textContent = "Could not reach the server. Please try again.";
    } finally {
      submitButton.disabled = false;
    }
  });

  return form;
}

// deletes your review DELETE /api/reviews/<id>
async function deleteReview(placeId, panel, reviewId) {
  if (!window.confirm("Delete your review? This can't be undone.")) return;

  try {
    const response = await fetch(`/api/reviews/${encodeURIComponent(reviewId)}`, {
      method: "DELETE",
      credentials: "same-origin"
    });
    if (!response.ok) throw new Error(`Server responded with ${response.status}`);

    await loadReviews(placeId, panel);
  } catch (error) {
    console.log("Could not delete review:", error);
  }
}
