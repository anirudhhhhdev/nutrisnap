import { Link } from "react-router-dom";
import PublicLayout from "../components/PublicLayout";

export default function Privacy() {
  return (
    <PublicLayout>
      <article className="prose">
        <h1>Privacy</h1>
        <p>NutriSnap is a student project. It has no ads and no analytics, and it doesn’t sell or share your data. This page says what is stored, for how long, and how to remove it.</p>

        <h2>What is stored</h2>
        <div className="table-wrap" role="region" aria-label="What is stored and for how long" tabIndex={0}>
          <table className="table">
            <thead><tr><th scope="col">What</th><th scope="col">Why</th><th scope="col">How long</th></tr></thead>
            <tbody>
              <tr><td>Name, email, and a hash of your password (never the password itself)</td><td>To sign you in</td><td>Until you delete your account</td></tr>
              <tr><td>Age, sex, height, weight, activity and goal, if you enter them</td><td>To calculate your targets</td><td>Until you change them or delete your account</td></tr>
              <tr><td>Meals and foods you add</td><td>Your diary and trends</td><td>Until you delete them or your account</td></tr>
              <tr><td>A small copy (up to 480 px) of each photo</td><td>The thumbnail in your diary</td><td>Deleted automatically about 24 hours after upload, even if you logged the meal</td></tr>
              <tr><td>An “embedding”: 512 numbers that describe a photo</td><td>To improve guesses for you when you correct one</td><td>Deleted with the photo, unless you corrected the guess. Then it is kept with your correction until you delete it</td></tr>
            </tbody>
          </table>
        </div>

        <h2>Photos</h2>
        <p>Your browser shrinks the photo before sending it, which also removes hidden data such as the GPS location. If your browser can’t do that, the original is sent, shrunk on the server and not kept. The dish is recognised on our own server; no other company’s AI service sees your photo.</p>
        <p>Your corrections only change the guesses in your own account. They are not used to train a shared model.</p>

        <h2>Trying it without an account, and the demo</h2>
        <p>A photo you try on the home page is analysed and then dropped; nothing is saved. The demo account is shared by everyone, so meals you add there can be seen by other visitors until it resets. Its photos are never stored.</p>

        <h2>How to delete your data</h2>
        <ul>
          <li>One meal: open it in the Diary and choose Remove. Its photo goes too.</li>
          <li>What the app learned from your corrections: <Link to="/profile">Profile</Link> → Personalisation and privacy.</li>
          <li>Everything: <Link to="/profile">Profile</Link> → Account and your data → Delete my account. It happens at once.</li>
        </ul>
        <p>You can download your data first, on the same page.</p>

        <h2>Where it is kept</h2>
        <p>The website is hosted by Vercel, the server by Render, and the database by MongoDB Atlas. As with most websites, these companies process technical data such as your IP address. We use the IP address, in memory only, to limit abuse. Your sign-in token is kept in this browser’s local storage; there are no tracking cookies.</p>
      </article>
    </PublicLayout>
  );
}
