import { Link } from "react-router-dom";

export default function Footer() {
  return (
    <footer className="footer">
      <span>NutriSnap · a student project, not medical advice</span>
      <nav aria-label="Footer">
        <Link to="/privacy">Privacy</Link>
        <Link to="/model">How recognition works</Link>
        <a href="https://github.com/anirudhhhhdev/nutrisnap" target="_blank" rel="noreferrer">Source code</a>
      </nav>
    </footer>
  );
}
