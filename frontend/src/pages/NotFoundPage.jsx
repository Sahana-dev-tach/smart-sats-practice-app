import { Link } from "react-router-dom";
import Mascot from "../components/common/Mascot";

export default function NotFoundPage() {
  return (
    <section className="card pop-in" style={{ textAlign: "center" }}>
      <Mascot size={120} />
      <h1>Oops! We can't find that page.</h1>
      <p>Let's go back and find something to practise.</p>
      <Link to="/" className="button button--primary">
        Go to the start
      </Link>
    </section>
  );
}
