pipeline {
    agent any
    stages {
        stage('Checkout Source Code') {
            steps {
                echo 'Source code checked out from GitHub'
            }
        }
        stage('Install Dependencies') {
            steps {
                bat 'pip install -r requirements.txt'
            }
        }
        stage('Run Tests') {
            steps {
                bat 'python -m py_compile app.py database.py'
            }
        }
        stage('Build Docker Image') {
            steps {
                bat 'docker build -t studentconnect:latest .'
            }
        }
        stage('Verify Docker Image') {
            steps {
                bat 'docker images studentconnect'
            }
        }
    }
}