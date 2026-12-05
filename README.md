# Food Suitability Search API

A FastAPI-based intelligent food search system that allows users to query nutritional information and food suitability using natural language processing powered by OpenAI's GPT models and LangChain.

## Features

- **Natural Language Queries**: Search for foods using plain English (e.g., "show me low-carb foods suitable for diabetes")
- **Nutritional Database**: Access to comprehensive food nutritional data including:
  - Glycemic Index
  - Calories, Carbohydrates, Protein, Fat
  - Suitability for Diabetes and Blood Pressure conditions
  - Mineral content (Sodium, Potassium, Magnesium, Calcium)
- **Web Interface**: Clean, responsive web UI for easy interaction
- **RESTful API**: JSON API endpoints for programmatic access
- **Intelligent Filtering**: AI-powered query interpretation to filter the food database

## Technology Stack

- **Backend**: FastAPI (Python web framework)
- **AI/ML**: LangChain + OpenAI GPT-4o-mini
- **Data Processing**: Pandas
- **Frontend**: HTML/CSS/JavaScript with Jinja2 templates
- **Server**: Uvicorn ASGI server

## Prerequisites

- Python 3.8+
- OpenAI API key
- Internet connection for AI model access

## Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd food_search_api
   ```

2. **Create a virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment variables**
   Create a `.env` file in the project root:
   ```env
   OPENAI_API_KEY=your_openai_api_key_here
   # Optional: load food data from a published Google Sheet instead of pred_food.csv
   GOOGLE_SHEET_CSV_URL=your_published_csv_url_here
   GOOGLE_SHEET_CACHE_TTL=300
   ```

## Usage

### Starting the Server

```bash
uvicorn app.main:app --reload
```

The API will be available at `http://localhost:8000`

### Web Interface

Navigate to `http://localhost:8000` in your browser to access the interactive web interface.

### API Endpoints

#### GET /metrics
- **Description**: Prometheus metrics for HTTP requests, search activity and the Python process.
- **Access**: Restrict this endpoint to your monitoring network in production.

#### GET /
- **Description**: Web interface homepage
- **Response**: HTML page with search functionality

#### POST /search
- **Description**: Search for foods using natural language
- **Request Body**:
  ```json
  {
    "query": "show me foods with low glycemic index suitable for diabetes"
  }
  ```
- **Response**: Filtered food data based on the query

#### GET /debug/df (Development Only)
- **Description**: Check dataframe status and basic info
- **Response**: DataFrame shape, columns, and sample count

### Example Queries

- "Show me low-carb foods"
- "Find foods suitable for diabetes with less than 200 calories"
- "What foods are good for blood pressure?"
- "Foods high in protein but low in sodium"
- "Low glycemic index foods under 150 calories"

## Project Structure

```
food_search_api/
├── app/
│   ├── main.py           # FastAPI application and routes
│   ├── chain.py          # LangChain integration and AI processing
│   ├── data.py           # Data loading and management
│   ├── security.py       # Security utilities for safe evaluation
│   └── pred_food.csv     # Food nutritional database
├── templates/
│   └── index.html        # Web interface template
├── requirements.txt      # Python dependencies
├── create_search_results_table.sql  # Database schema
└── README.md            # This file
```

## Data Schema

The food database includes the following columns:

| Column | Type | Description |
|--------|------|-------------|
| Food Name | string | Name of the food item |
| Glycemic Index | int | Glycemic index value |
| Calories | int | Calories per serving |
| Carbohydrates | float | Carbohydrate content (g) |
| Protein | float | Protein content (g) |
| Fat | float | Fat content (g) |
| Suitable for Diabetes | string | Diabetes suitability indicator |
| Suitable for Blood Pressure | int | Blood pressure suitability (0/1) |
| Sodium Content | int | Sodium content (mg) |
| Potassium Content | int | Potassium content (mg) |
| Magnesium Content | int | Magnesium content (mg) |
| Calcium Content | int | Calcium content (mg) |

## Development

### Local monitoring with Prometheus and Grafana

Install Docker with Compose and add a strong `GRAFANA_ADMIN_PASSWORD` to the
existing `.env` file alongside `OPENAI_API_KEY`. The app uses the other settings
in that file as usual; configure `DATABASE_URL` if search history is needed.
Then run:

```bash
docker compose up --build -d
```

Open Grafana at http://localhost:3000 and sign in as `admin` using the password
from `.env`. Open the provisioned **Food Search** dashboard. Prometheus is
available at http://localhost:9090 and the app at http://localhost:8000.
Generate some traffic and allow at least two 15-second scrapes for rate graphs
to populate. To stop the stack, run `docker compose down`; named volumes retain
Prometheus data and Grafana settings. Grafana applies the admin password only
when its database is first created; change an existing password in Grafana.

The dashboard displays request rates, HTTP 4xx/5xx rates, request latency,
search rates, 24-hour search counts and search latency, plus process memory. Search outcomes distinguish
results, empty results and processing errors for the form and API. All calls to
the search processor count, including blank queries; counters reset on app
restart. Metrics contain no search text, email or user identifiers, and unknown
request paths are grouped. The local stack binds its ports to localhost, but
`/metrics` itself is unauthenticated: restrict it at the network or proxy layer
before deploying publicly. This configuration assumes one app process; multiple
workers need Prometheus multiprocess configuration and are not supported here.

For the production stack, use `docker compose -f docker-compose.yml` explicitly:
`compose.yaml` is the separate local stack and takes precedence by default.
Copy `docker-compose.yml` and the `monitoring` directory to the server together,
and set `GRAFANA_ADMIN_PASSWORD` in the server's `.env`. Run
`docker compose -f docker-compose.yml up -d prometheus grafana` after deploying
the updated app image. Prometheus scrapes the production app using its `app`
network alias; Grafana and Prometheus ports are bound to server localhost.
Access them through a secure tunnel and restrict the app's `/metrics` endpoint
at the public proxy. Preserve the named volumes for monitoring data.

### Search history database

Homepage searches are saved in PostgreSQL in the `food_search_history` table.
Create the table before enabling the database connection:

```sql
CREATE TABLE food_search_history (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    user_query TEXT NOT NULL,
    username TEXT,
    email TEXT,
    is_anonymous BOOLEAN NOT NULL,
    searched_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

For an existing table, add the email column before running the updated app:

```sql
ALTER TABLE food_search_history ADD COLUMN email TEXT;
```

Set `DATABASE_URL` to the PostgreSQL connection URL in `.env` or the deployment
environment. PostgreSQL URLs using `postgresql://`, `postgresql+psycopg://`,
or the legacy `postgresql+psycopg2://` format all use psycopg 3. Signed-in
searches include the Google display name and email when available; anonymous
searches have neither. Existing records will have a null
email. Records are retained until manually deleted. Restrict access to this table
because search text and email addresses can contain sensitive information. If a
save fails, an error is logged and the search still runs; the missed save is not
retried.

### Google user database

Google sign-ins are stored in the `users` table. Create it if it does not exist:

```sql
CREATE TABLE users (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email TEXT UNIQUE,
    google_sub TEXT UNIQUE,
    name TEXT,
    picture TEXT,
    is_anonymous BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

If the existing `users` table has the columns defined by the original model,
add the Google fields instead:

```sql
ALTER TABLE users ADD COLUMN google_sub TEXT UNIQUE;
ALTER TABLE users ADD COLUMN name TEXT;
ALTER TABLE users ADD COLUMN picture TEXT;
```

Each Google account is identified by its Google account ID (`google_sub`); later
sign-ins update its profile. Existing records are not automatically linked by
email. A conflicting email or other database error is logged and login continues,
but the user record is not saved. Restrict access to this personal information.

### Running in Development Mode

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Environment Variables

- `OPENAI_API_KEY`: Required for AI functionality
- `GOOGLE_SHEET_CSV_URL`: Optional. Publish your Google Sheet to the web as CSV (File > Share > Publish to web > CSV) and paste the link here to load food data from the sheet instead of `app/pred_food.csv`. If unset, or if the sheet can't be reached, the app falls back to the local CSV.
- `GOOGLE_SHEET_CACHE_TTL`: Optional. Seconds to cache the sheet data before re-fetching (default `300`). Lets you edit the sheet and see changes without redeploying.

### Security Notes

- The `/debug/df` endpoint should be removed or secured in production
- Consider implementing authentication for production deployments
- Review and secure any eval operations in the codebase

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add some amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Support

For support, please open an issue in the GitHub repository or contact the development team.

## Version History

- **1.0.0**: Initial release with natural language food search functionality

