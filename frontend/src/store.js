import { configureStore } from '@reduxjs/toolkit';
import rcaReducer from './rcaSlice';

// The whole module has one slice, mounted as state.rca.
export const store = configureStore({
  reducer: {
    rca: rcaReducer,
  },
});
