// components/StarRating.jsx — clickable 1-5 stars
import React from "react";

export default function StarRating({ value, onChange, readOnly = false, max = 5 }) {
  const stars = [];
  for (let i = 1; i <= max; i++) {
    stars.push(
      <button
        key={i}
        type="button"
        className={i <= value ? "on" : ""}
        onClick={() => !readOnly && onChange?.(i)}
        aria-label={`${i} star${i > 1 ? "s" : ""}`}
      >
        {"★"}
      </button>
    );
  }
  return <div className={`stars ${readOnly ? "readonly" : ""}`}>{stars}</div>;
}
