import { useEffect, useMemo, useState } from "react";

const sections = ["world", "india", "business", "technology", "science", "environment", "society"];
const sectionNames = {
  world: "World",
  india: "India",
  business: "Business",
  technology: "Technology",
  science: "Science",
  environment: "Environment",
  society: "Society",
};

function formatDate(value) {
  return new Intl.DateTimeFormat("en-IN", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "Asia/Kolkata",
  }).format(new Date(`${value}T00:00:00+05:30`));
}

function formatTime(value) {
  return new Intl.DateTimeFormat("en-IN", {
    hour: "numeric",
    minute: "2-digit",
    timeZone: "Asia/Kolkata",
  }).format(new Date(value));
}

function Story({ story, lead = false }) {
  return (
    <article className={lead ? "story story--lead" : "story"}>
      <div className="story__meta">
        <span className="story__category">{sectionNames[story.category] || story.category}</span>
        <span>{formatTime(story.published_at)} IST</span>
        <span>{story.sources.length} {story.sources.length === 1 ? "source" : "sources"}</span>
      </div>
      <h2>{story.title}</h2>
      <p className="story__summary">{story.summary}</p>
      {story.why_it_matters && (
        <p className="story__analysis"><strong>Why it matters</strong> {story.why_it_matters}</p>
      )}
      <div className="story__footer">
        <span className="importance">Importance {story.importance}/10</span>
        <details>
          <summary>Sources</summary>
          <ul>
            {story.sources.map((source) => (
              <li key={source.url}><a href={source.url} target="_blank" rel="noreferrer">{source.name}: {source.title}</a></li>
            ))}
          </ul>
        </details>
      </div>
    </article>
  );
}

function Edition({ edition }) {
  const storyById = useMemo(() => new Map(edition.stories.map((story) => [story.id, story])), [edition]);
  const lead = edition.stories[0];
  const sectionsWithStories = edition.sections.map((section) => ({
    ...section,
    stories: section.stories.filter((id) => id !== lead?.id && storyById.has(id)),
  })).filter((section) => section.stories.length > 0);

  return (
    <>
      <header className="masthead">
        <div className="masthead__topline"><span>Independent daily reading</span><span>{edition.stats.articles_in} reports in · {edition.stats.stories_out} stories out</span></div>
        <div className="masthead__main">
          <div>
            <p className="kicker">The Daily Brief</p>
            <h1>A clearer morning.</h1>
            <p className="deck">The essential world story, with the noise taken out.</p>
          </div>
          <div className="edition-stamp"><span>Edition</span><strong>{edition.edition_date}</strong><small>Updated {formatTime(edition.generated_at)} IST</small></div>
        </div>
        <nav className="section-nav" aria-label="Sections">
          {sections.map((section) => <a key={section} href={`#${section}`}>{sectionNames[section]}</a>)}
        </nav>
      </header>

      <main>
        {lead && <section className="lead-wrap" aria-labelledby="lead-heading"><div className="lead-label" id="lead-heading">The lead</div><Story story={lead} lead /></section>}
        <div className="section-grid">
          {sectionsWithStories.map((section) => {
            const stories = section.stories.map((id) => storyById.get(id)).filter(Boolean);
            return <section className="brief-section" id={section.key} key={section.key}><div className="section-heading"><h2>{sectionNames[section.key] || section.key}</h2><span>{stories.length} {stories.length === 1 ? "story" : "stories"}</span></div><div className="story-list">{stories.map((story) => <Story key={story.id} story={story} />)}</div></section>;
          })}
        </div>
      </main>
      <footer><span>The Daily Brief</span><span>Public sources. Clear attribution. No tracking.</span></footer>
    </>
  );
}

function App() {
  const [state, setState] = useState({ status: "loading", edition: null, message: "" });
  useEffect(() => {
    const base = import.meta.env.BASE_URL;
    fetch(`${base}data/editions/index.json`)
      .then((response) => { if (!response.ok) throw new Error("Edition index unavailable"); return response.json(); })
      .then((index) => fetch(`${base}data/editions/${index.latest}.json`))
      .then((response) => { if (!response.ok) throw new Error("Latest edition unavailable"); return response.json(); })
      .then((edition) => setState({ status: "ready", edition, message: "" }))
      .catch((error) => setState({ status: "error", edition: null, message: error.message }));
  }, []);

  if (state.status === "loading") return <div className="status-screen"><p>Opening the morning edition…</p></div>;
  if (state.status === "error") return <div className="status-screen"><p className="kicker">The Daily Brief</p><h1>No edition found.</h1><p>{state.message}. Run the collector and processor, then build again.</p></div>;
  return <Edition edition={state.edition} />;
}

export default App;
