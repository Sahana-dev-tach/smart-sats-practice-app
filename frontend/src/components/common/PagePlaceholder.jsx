/*
  A temporary card for screens that are built in later steps.
  Each page replaces it with its real content.
*/
export default function PagePlaceholder({ icon: Icon, title, description, colour = "purple" }) {
  return (
    <section className={`card card--${colour} pop-in`}>
      <span className="card__icon">
        <Icon size={30} aria-hidden="true" />
      </span>
      <h1>{title}</h1>
      <p>{description}</p>
    </section>
  );
}
