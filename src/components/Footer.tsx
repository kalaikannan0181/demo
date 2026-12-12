import { ArrowUpRight } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

export function Footer() {
  const [subscribed, setSubscribed] = useState(false);
  return (
    <footer className="footer">
      <div className="footer-top">
        <div>
          <p className="eyebrow">VAEL / SAREE ATELIER · NEW DELHI</p>
          <h2>
            Draped in heritage,
            <br />
            woven for today.
          </h2>
        </div>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            setSubscribed(true);
          }}
        >
          <label htmlFor="email">
            {subscribed
              ? "Welcome to the private loom list — we will share upcoming heirloom weaves."
              : "Private trousseau previews, loom dispatches and seasonal saree edits."}
          </label>
          <div>
            <input id="email" type="email" placeholder="Your email address" required />
            <button aria-label="Subscribe">
              <ArrowUpRight />
            </button>
          </div>
        </form>
      </div>
      <div className="footer-bottom">
        <nav>
          <Link to="/shop">All Sarees</Link>
          <Link to="/cart">Shopping Bag</Link>
          <Link to="/account">Client Account</Link>
          <a href="/#collections">Weaves</a>
        </nav>
        <p>© 2026 VAEL Saree Atelier. Handwoven in India.</p>
        <a href="https://instagram.com" aria-label="Instagram" target="_blank" rel="noreferrer">
          IG
        </a>
      </div>
    </footer>
  );
}
