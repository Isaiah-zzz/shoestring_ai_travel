import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import DatePicker from 'react-datepicker';
import 'react-datepicker/dist/react-datepicker.css';

const STEPS = [
  { id: 'route', title: 'Where & when', kicker: 'Step 1 of 3' },
  { id: 'party', title: 'Travelers & budget', kicker: 'Step 2 of 3' },
  { id: 'review', title: 'Review your brief', kicker: 'Step 3 of 3' },
];

const formatDate = (date) => {
  if (!date) return '—';
  return date.toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
};

function TripBrief({ formData, setFormData, onSubmit, onBack, errors }) {
  const [step, setStep] = useState(0);
  const [localErrors, setLocalErrors] = useState({});

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData((prev) => ({ ...prev, [name]: value }));
    setLocalErrors((prev) => ({ ...prev, [name]: undefined }));
  };

  const handleDateChange = (dates) => {
    const [start, end] = dates;
    setFormData((prev) => ({ ...prev, startDate: start, endDate: end }));
    setLocalErrors((prev) => ({ ...prev, dates: undefined }));
  };

  const validateStep = (index) => {
    const next = {};
    if (index === 0) {
      if (!formData.destination.trim()) next.destination = 'Enter a destination.';
      if (!formData.origin.trim()) next.origin = 'Enter a departure city.';
      if (!formData.startDate || !formData.endDate) {
        next.dates = 'Choose start and end dates.';
      } else if (formData.endDate < formData.startDate) {
        next.dates = 'End date must be after the start date.';
      }
    }
    if (index === 1) {
      if (!formData.people.trim()) next.people = 'How many people are traveling?';
      else if (!/^\d+$/.test(formData.people.trim()) || Number(formData.people) < 1) {
        next.people = 'Enter a whole number of at least 1.';
      }
      if (!formData.budget.trim()) next.budget = 'Add a trip budget.';
    }
    setLocalErrors(next);
    return Object.keys(next).length === 0;
  };

  const goNext = () => {
    if (!validateStep(step)) return;
    setStep((s) => Math.min(s + 1, STEPS.length - 1));
  };

  const goPrev = () => {
    if (step === 0) {
      onBack();
      return;
    }
    setStep((s) => s - 1);
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    const routeOk = validateStep(0);
    const partyErrors = {};
    if (!formData.people.trim()) partyErrors.people = 'How many people are traveling?';
    else if (!/^\d+$/.test(formData.people.trim()) || Number(formData.people) < 1) {
      partyErrors.people = 'Enter a whole number of at least 1.';
    }
    if (!formData.budget.trim()) partyErrors.budget = 'Add a trip budget.';

    if (!routeOk || Object.keys(partyErrors).length > 0) {
      setLocalErrors((prev) => ({ ...prev, ...partyErrors }));
      setStep(Object.keys(partyErrors).length && routeOk ? 1 : 0);
      return;
    }
    onSubmit();
  };

  const fieldErrors = { ...localErrors, ...errors };
  const current = STEPS[step];

  return (
    <section className="panel brief">
      <header className="brief-header">
        <p className="brief-kicker">{current.kicker}</p>
        <h2 className="brief-title">{current.title}</h2>
        <div className="step-dots" role="tablist" aria-label="Trip brief steps">
          {STEPS.map((s, i) => (
            <button
              key={s.id}
              type="button"
              className={`step-dot${i === step ? ' is-active' : ''}${i < step ? ' is-done' : ''}`}
              aria-label={s.title}
              aria-current={i === step ? 'step' : undefined}
              onClick={() => {
                if (i < step) setStep(i);
                else if (i > step && validateStep(step)) setStep(i);
              }}
            />
          ))}
        </div>
      </header>

      <form onSubmit={handleSubmit}>
        <AnimatePresence mode="wait">
          <motion.div
            key={current.id}
            initial={{ opacity: 0, x: 16 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -16 }}
            transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
            className="form-grid"
          >
            {step === 0 && (
              <>
                <div className="form-row">
                  <div className="form-group">
                    <label htmlFor="destination">Destination</label>
                    <input
                      id="destination"
                      name="destination"
                      value={formData.destination}
                      onChange={handleChange}
                      placeholder="e.g. Lisbon"
                      className={fieldErrors.destination ? 'input-error' : ''}
                      autoComplete="off"
                    />
                    {fieldErrors.destination && (
                      <p className="error-message">{fieldErrors.destination}</p>
                    )}
                  </div>
                  <div className="form-group">
                    <label htmlFor="origin">From</label>
                    <input
                      id="origin"
                      name="origin"
                      value={formData.origin}
                      onChange={handleChange}
                      placeholder="e.g. New York"
                      className={fieldErrors.origin ? 'input-error' : ''}
                      autoComplete="off"
                    />
                    {fieldErrors.origin && (
                      <p className="error-message">{fieldErrors.origin}</p>
                    )}
                  </div>
                </div>
                <div className="form-group">
                  <label htmlFor="dates">Dates</label>
                  <DatePicker
                    id="dates"
                    selected={formData.startDate}
                    onChange={handleDateChange}
                    startDate={formData.startDate}
                    endDate={formData.endDate}
                    selectsRange
                    placeholderText="Select travel dates"
                    dateFormat="MMM d, yyyy"
                    className={fieldErrors.dates ? 'input-error' : ''}
                    autoComplete="off"
                    minDate={new Date()}
                  />
                  {fieldErrors.dates && (
                    <p className="error-message">{fieldErrors.dates}</p>
                  )}
                </div>
              </>
            )}

            {step === 1 && (
              <>
                <div className="form-group">
                  <label htmlFor="people">Travelers</label>
                  <input
                    id="people"
                    name="people"
                    inputMode="numeric"
                    value={formData.people}
                    onChange={handleChange}
                    placeholder="e.g. 2"
                    className={fieldErrors.people ? 'input-error' : ''}
                  />
                  {fieldErrors.people && (
                    <p className="error-message">{fieldErrors.people}</p>
                  )}
                </div>
                <div className="form-group">
                  <label htmlFor="budget">Trip budget</label>
                  <input
                    id="budget"
                    name="budget"
                    value={formData.budget}
                    onChange={handleChange}
                    placeholder="e.g. 2500 USD"
                    className={fieldErrors.budget ? 'input-error' : ''}
                  />
                  {fieldErrors.budget && (
                    <p className="error-message">{fieldErrors.budget}</p>
                  )}
                </div>
                <div className="form-group">
                  <label htmlFor="daily_spending_budget">Daily spend per person (optional)</label>
                  <input
                    id="daily_spending_budget"
                    name="daily_spending_budget"
                    value={formData.daily_spending_budget}
                    onChange={handleChange}
                    placeholder="e.g. 80 USD"
                  />
                </div>
              </>
            )}

            {step === 2 && (
              <ul className="review-list">
                <li>
                  <span>Route</span>
                  <span>
                    {formData.origin || '—'} → {formData.destination || '—'}
                  </span>
                </li>
                <li>
                  <span>Dates</span>
                  <span>
                    {formatDate(formData.startDate)} – {formatDate(formData.endDate)}
                  </span>
                </li>
                <li>
                  <span>Travelers</span>
                  <span>{formData.people || '—'}</span>
                </li>
                <li>
                  <span>Budget</span>
                  <span>{formData.budget || '—'}</span>
                </li>
                <li>
                  <span>Daily spend</span>
                  <span>{formData.daily_spending_budget || 'Not set'}</span>
                </li>
              </ul>
            )}
          </motion.div>
        </AnimatePresence>

        {errors.form && step === 2 && (
          <p className="error-message" style={{ marginTop: '1rem' }}>
            {errors.form}
          </p>
        )}

        <div className="brief-actions">
          <button type="button" className="btn btn-text" onClick={goPrev}>
            {step === 0 ? 'Back' : 'Previous'}
          </button>
          {step < STEPS.length - 1 ? (
            <button type="button" className="btn btn-primary" onClick={goNext}>
              Continue
            </button>
          ) : (
            <button type="submit" className="btn btn-primary">
              Build itinerary
            </button>
          )}
        </div>
      </form>
    </section>
  );
}

export default TripBrief;
