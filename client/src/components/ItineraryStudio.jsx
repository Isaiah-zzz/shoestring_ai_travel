import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { motion } from 'framer-motion';

function ItineraryStudio({ reportData, summary, onPlanAnother }) {
  const hasMap = Boolean(reportData?.map);

  return (
    <section className="itinerary">
      <div className="itinerary-bar">
        <div>
          <h1>Your itinerary</h1>
          {summary && <p>{summary}</p>}
        </div>
        <motion.button
          type="button"
          className="btn btn-ghost"
          whileTap={{ scale: 0.98 }}
          onClick={onPlanAnother}
        >
          Plan another
        </motion.button>
      </div>

      <div className={`itinerary-layout${!hasMap ? ' itinerary-layout--solo' : ''}`}>
        <article className="itinerary-doc">
          {reportData?.markdown ? (
            <div className="markdown-content">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {reportData.markdown}
              </ReactMarkdown>
            </div>
          ) : (
            <p style={{ color: 'var(--sand-muted)' }}>No itinerary content was returned.</p>
          )}
        </article>

        {hasMap && (
          <aside className="itinerary-map">
            <h2>Trip map</h2>
            <p>Open a pin for place details.</p>
            <iframe
              className="map-frame"
              title="Trip map"
              srcDoc={reportData.map}
              scrolling="no"
            />
          </aside>
        )}
      </div>
    </section>
  );
}

export default ItineraryStudio;
