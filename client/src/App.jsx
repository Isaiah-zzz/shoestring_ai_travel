import { useState, useRef } from 'react';
import { fetchEventSource } from '@microsoft/fetch-event-source';
import './App.css';

import LandingHero from './components/LandingHero';
import TripBrief from './components/TripBrief';
import PlanningTheater from './components/PlanningTheater';
import ItineraryStudio from './components/ItineraryStudio';

const formatDate = (date) => {
  if (!date) return '';
  const year = date.getFullYear();
  const month = (date.getMonth() + 1).toString().padStart(2, '0');
  const day = date.getDate().toString().padStart(2, '0');
  return `${year}-${month}-${day}`;
};

const emptyForm = {
  destination: '',
  origin: '',
  startDate: null,
  endDate: null,
  people: '',
  budget: '',
  daily_spending_budget: '',
};

function App() {
  const [phase, setPhase] = useState('landing');
  const [formData, setFormData] = useState(emptyForm);
  const [agentStatus, setAgentStatus] = useState('');
  const [reportData, setReportData] = useState({ markdown: '', map: null });
  const [errors, setErrors] = useState({});

  const abortControllerRef = useRef(null);

  const API_URL = `${import.meta.env.VITE_API_URL || 'http://localhost:8000'}/plan-trip-stream`;

  const summaryLine = [
    formData.origin && formData.destination
      ? `${formData.origin} → ${formData.destination}`
      : null,
    formData.startDate && formData.endDate
      ? `${formatDate(formData.startDate)} – ${formatDate(formData.endDate)}`
      : null,
  ]
    .filter(Boolean)
    .join(' · ');

  const cancelPlanning = () => {
    abortControllerRef.current?.abort();
    abortControllerRef.current = null;
    setAgentStatus('');
    setPhase('brief');
  };

  const handlePlanTrip = async () => {
    setErrors({});
    setReportData({ markdown: '', map: null });
    setAgentStatus('Connecting…');
    setPhase('planning');

    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    abortControllerRef.current = new AbortController();
    const signal = abortControllerRef.current.signal;

    const { destination, origin, startDate, endDate, people, budget, daily_spending_budget } =
      formData;

    const formattedDates = `${formatDate(startDate)} to ${formatDate(endDate)}`;
    const dailyClause = daily_spending_budget?.trim()
      ? ` Also, we plan to have a daily spending budget of about ${daily_spending_budget} per person.`
      : '';
    const user_query = `Plan a trip to ${destination} from ${origin}. Dates: ${formattedDates}. Number of people: ${people}. Our budget is around ${budget}.${dailyClause}`;

    try {
      await fetchEventSource(API_URL, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ user_query }),
        signal,
        openWhenHidden: true,

        async onopen(response) {
          if (
            response.ok &&
            response.headers.get('content-type')?.startsWith('text/event-stream')
          ) {
            return;
          }
          throw new Error(`Server connection error. Status: ${response.status}`);
        },

        onmessage(event) {
          try {
            if (event.event === 'status') {
              const data = JSON.parse(event.data);
              setAgentStatus(data.message);
            } else if (event.event === 'final_report') {
              const data = JSON.parse(event.data);
              setReportData({
                markdown: data.markdown_report,
                map: data.map_html,
              });
              setAgentStatus('');
              setPhase('itinerary');
              abortControllerRef.current?.abort();
            } else if (event.event === 'error') {
              const data = JSON.parse(event.data);
              setErrors({ form: data.message || 'An error occurred while planning.' });
              abortControllerRef.current?.abort();
            }
          } catch (e) {
            console.log('Message parse error', e);
          }
        },

        onclose() {
          console.log('Connection closed by the server.');
        },

        onerror(err) {
          console.error('Stream connection error:', err);
          if (signal.aborted) {
            throw err;
          }
          setErrors({
            form: 'Connection lost before the itinerary was ready. Try again in a moment.',
          });
          throw err;
        },
      });
    } catch (err) {
      if (signal.aborted) {
        return;
      }
      console.error('Fetch error:', err);
      setErrors((prev) =>
        prev.form
          ? prev
          : { form: 'Could not reach the planning service. Check your connection and try again.' }
      );
    }
  };

  const handlePlanAnother = () => {
    setReportData({ markdown: '', map: null });
    setErrors({});
    setAgentStatus('');
    setFormData(emptyForm);
    setPhase('landing');
  };

  return (
    <div className="App">
      <div className="App-backdrop" aria-hidden="true" />
      <div className="App-shell">
        {phase === 'landing' && (
          <LandingHero onStart={() => setPhase('brief')} />
        )}

        {phase === 'brief' && (
          <TripBrief
            formData={formData}
            setFormData={setFormData}
            onSubmit={handlePlanTrip}
            onBack={() => setPhase('landing')}
            errors={errors}
          />
        )}

        {phase === 'planning' && (
          <PlanningTheater
            agentStatus={agentStatus}
            error={errors.form}
            onCancel={cancelPlanning}
            onRetry={() => {
              setErrors({});
              handlePlanTrip();
            }}
            onEditBrief={() => {
              setErrors({});
              setPhase('brief');
            }}
          />
        )}

        {phase === 'itinerary' && (
          <ItineraryStudio
            reportData={reportData}
            summary={summaryLine}
            onPlanAnother={handlePlanAnother}
          />
        )}
      </div>
    </div>
  );
}

export default App;
