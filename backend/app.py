from flask import Flask

# Create the Flask application
app = Flask(__name__)

# Home route
@app.route("/")
def home():
    return "Welcome to CodeNova Compiler!"

# Test API route
@app.route("/api/health")
def health():
    return {"status": "CodeNova backend is running!"}

# Run the server
if __name__ == "__main__":
    app.run(debug=True)