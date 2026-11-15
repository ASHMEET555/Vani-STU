# Vercel Deployment Guide for VaniSTU Website

This website is ready for 1-click deployment on Vercel with zero external servers.

## Steps to Deploy on Vercel

1. **Import Repository:**
   - Log into [Vercel](https://vercel.com) and click **Add New... > Project**.
   - Select this repository (`gnani-ai-hackathon`).

2. **Project Settings:**
   - **Framework Preset:** `Vite`
   - **Root Directory:** Click "Edit" and choose `website`
   - **Build Command:** `npm run build` (default)
   - **Output Directory:** `dist` (default)

3. **Environment Variables:**
   Add these under **Environment Variables**:
   - `GEMINI_API_KEY`: Your Gemini API key
   - `GEMINI_MODEL`: `gemini-3.8-flash` (optional, defaults to `gemini-3.8-flash`)

4. **Click Deploy:**
   - Vercel deploys the static frontend to its global edge network.
   - Serverless functions in `website/api/` automatically handle `/api/health`, `/api/agent-reply`, and `/api/ask`.
   - Your `GEMINI_API_KEY` stays 100% server-side and is never exposed to the client.
