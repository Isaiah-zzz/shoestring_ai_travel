import { motion } from 'framer-motion';

function LandingHero({ onStart }) {
  return (
    <section className="landing">
      <motion.div
        initial={{ opacity: 0, y: 28 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
      >
        <h1 className="landing-brand">Shoestring</h1>
        <p className="landing-line">
          The budget-minimizing, danger-maxing backpacking travel planner.
        </p>
        <div className="landing-actions">
          <motion.button
            type="button"
            className="btn btn-primary"
            whileHover={{ y: -2 }}
            whileTap={{ scale: 0.98 }}
            onClick={onStart}
          >
            Pack a trip
          </motion.button>
        </div>
      </motion.div>
    </section>
  );
}

export default LandingHero;
