import React from 'react';
import ReactDOM from 'react-dom/client';
import './components/index.css'; 
import App from './App';

/**
 * The entry point for the React application.
 * This connects the React component tree to the HTML 'root' element.
 */
const root = ReactDOM.createRoot(document.getElementById('root'));

root.render(
  <React.StrictMode>
    {/* The App component contains the Sidebar, Chat Interface, 
      and logic to communicate with your Python FastAPI backend.
    */}
    <App />
  </React.StrictMode>
);