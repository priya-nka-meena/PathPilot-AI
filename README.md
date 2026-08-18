# PathPilot-AI

An AI-powered career intelligence platform that combines machine learning, live job market data, and LLMs to provide personalized career guidance, resume analysis, skill-gap detection, AI mentoring, and customized learning roadmaps.

## Features

- **AI Career Chat**: Interactive AI mentor powered by Google Gemini for personalized career advice
- **Profile Management**: Comprehensive user profile with education, skills, experience, and career goals
- **JWT Authentication**: Secure authentication with access/refresh tokens
- **Job Data Integration**: Support for PostgreSQL job datasets and live job APIs (Adzuna)
- **Conversation Persistence**: Chat history with user isolation and conversation management
- **Responsive UI**: Modern React frontend with TailwindCSS styling

## Tech Stack

### Backend
- **Framework**: Django REST Framework
- **Authentication**: JWT (SimpleJWT)
- **Database**: SQLite (development), PostgreSQL (production)
- **AI/ML**: Google Gemini API
- **Job Data**: Adzuna API integration
- **Python**: 3.10+

### Frontend
- **Framework**: React + Vite
- **Styling**: TailwindCSS
- **State Management**: React Hooks
- **HTTP Client**: Axios
- **Icons**: Lucide React
- **Markdown**: react-markdown + react-syntax-highlighter

## Project Structure

```
PathPilot-AI/
├── backend/
│   ├── apps/
│   │   ├── accounts/          # User authentication
│   │   ├── profiles/          # User profile management
│   │   ├── ai_chat/           # AI chat functionality
│   │   │   ├── services/      # LLM, job retrieval, context building
│   │   │   ├── models.py      # Conversation, Message models
│   │   │   └── views.py       # Chat API endpoints
│   │   └── common/            # Shared configurations
│   ├── core/                  # Django settings
│   └── manage.py
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── ai_chat/       # AI chat UI components
│   │   │   ├── auth/          # Authentication components
│   │   │   └── dashboard/     # Dashboard layout
│   │   ├── pages/             # Page components
│   │   └── services/          # API services
│   └── package.json
└── README.md
```

## Setup Instructions

### Prerequisites
- Python 3.10+
- Node.js 18+
- PostgreSQL (optional, for production)

### Backend Setup

1. Navigate to the backend directory:
```bash
cd backend
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Configure environment variables:
```bash
cp .env.example .env
# Edit .env with your configuration
```

5. Run migrations:
```bash
python manage.py migrate
```

6. Start the development server:
```bash
python manage.py runserver
```

The backend will be available at → `http://127.0.0.1:8000`

### Frontend Setup

1. Navigate to the frontend directory:
```bash
cd frontend
```

2. Install dependencies:
```bash
npm install
```

3. Start the development server:
```bash
npm run dev
```

The frontend will be available at → `http://localhost:5173`

## Environment Variables

### Backend (.env)
```env
DJANGO_SECRET_KEY=your-secret-key
DJANGO_DEBUG=1
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DATABASE_URL=postgres://user:pass@host:port/dbname  # Optional
CORS_ALLOW_ALL=1

# AI Configuration
LLM_PROVIDER=gemini
GEMINI_API_KEY=your-gemini-api-key

# Live Job API
ADZUNA_APP_ID=your-adzuna-app-id
ADZUNA_APP_KEY=your-adzuna-app-key
```

## API Endpoints

### Authentication
- `POST /api/auth/register/` - User registration
- `POST /api/auth/login/` - User login (returns JWT tokens)
- `POST /api/auth/logout/` - User logout (blacklists refresh token)
- `GET /api/auth/me/` - Get current user info

### Profile
- `GET /api/profile/` - Get user profile
- `PUT /api/profile/` - Update user profile

### AI Chat
- `POST /api/ai/chat/` - Send message and get AI response
- `GET /api/ai/chat/history/` - Get conversation history
- `GET /api/ai/chat/{id}/` - Get specific conversation
- `DELETE /api/ai/chat/{id}/` - Delete conversation
- `DELETE /api/ai/chat/history/` - Delete all conversations

## Authentication Flow

1. User registers/logs in via frontend
2. Backend validates credentials and returns JWT tokens (access + refresh)
3. Frontend stores tokens in localStorage
4. Axios interceptor automatically includes access token in Authorization header
5. Backend validates JWT on protected endpoints
6. On 401 errors, tokens are cleared and user is redirected to login

## AI Chat Architecture

The AI chat system uses a modular service architecture:

- **LLM Service**: Handles AI response generation using Google Gemini
- **Context Builder**: Builds user context from profile and conversation history
- **Job Retriever**: Fetches relevant jobs from PostgreSQL dataset and live APIs
- **Prompt Builder**: Constructs prompts with user context and job data
- **Response Formatter**: Formats AI responses with sources and suggested questions
- **Chat Service**: Orchestrates all services for complete chat functionality

## Demo Mode

The system runs in demo mode when `GEMINI_API_KEY` is not configured:
- AI responses are contextual demo messages
- Job retrieval gracefully handles missing database/API credentials
- Full functionality available once API keys are configured

## Development

### Running Tests
```bash
# Backend
cd backend
python manage.py test

# Frontend
cd frontend
npm test
```

### Code Style
- Backend: PEP 8 compliant
- Frontend: ESLint + Prettier

## Deployment

### Backend Deployment
1. Set `DJANGO_DEBUG=0` in production
2. Configure PostgreSQL database
3. Set strong `DJANGO_SECRET_KEY`
4. Configure CORS for production domain
5. Use Gunicorn or similar WSGI server

### Frontend Deployment
1. Build for production: `npm run build`
2. Serve static files with Nginx or similar
3. Configure API proxy for production backend

## Troubleshooting

### Common Issues

**401 Unauthorized Errors**
- Verify tokens are stored in localStorage
- Check Axios interceptor is attaching Authorization header
- Ensure backend JWT validation is working
- Verify token hasn't expired

**AI Chat Not Responding**
- Check `GEMINI_API_KEY` is configured in .env
- Verify API key is valid
- Check backend logs for initialization errors
- System runs in demo mode without API key

**Profile Data Not Saving**
- Verify user is authenticated
- Check profile serializer validation
- Ensure database connection is working
- Check backend logs for errors

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Write tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License.

## Support

For issues and questions, please open an issue on the repository.
