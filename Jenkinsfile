// Requires a MULTIBRANCH pipeline job (stages use `when { branch ... }`).
//   feature/*  -> lint + unit test only
//   develop    -> + build/push image, deploy SIT, smoke test
//   release/*  -> + QA approval -> UAT -> Release Manager approval -> Pre-Prod
// Build once, deploy many.
// Commit -> lint/unit test -> (Sonar) -> build image ONCE -> push -> SIT -> smoke
//        -> QA approval -> UAT -> smoke -> Release Manager approval -> Pre-Prod -> smoke
// Any failed post-deploy check reverts the promotion commit in the GitOps repo.

pipeline {
  agent any

  options {
    timestamps()
    disableConcurrentBuilds()          // one promotion at a time, keeps rollback commits sane
    timeout(time: 2, unit: 'HOURS')
    buildDiscarder(logRotator(numToKeepStr: '30'))
  }

  parameters {
    booleanParam(name: 'RUN_SONAR', defaultValue: false, description: 'Run SonarQube scan (needs Sonar server configured in Jenkins)')
    booleanParam(name: 'SIMULATE_BAD_RELEASE', defaultValue: false, description: 'Demo only: builds an image whose health probes fail, to prove automated rollback')
  }

  environment {
    // ---- edit these for your setup ----
    REGISTRY_USER   = 'sandhyaakhil123'
    IMAGE_NAME      = "docker.io/${REGISTRY_USER.toLowerCase()}/demo-app"
    GITOPS_REPO     = 'github.com/SandhyaAkhil123/devops-cicd-gitops.git'
    NODE_IP         = '172.31.45.135'          // reachable from the Jenkins agent
    SIT_URL         = "http://${NODE_IP}:30081"
    UAT_URL         = "http://${NODE_IP}:30082"
    PREPROD_URL     = "http://${NODE_IP}:30083"
    QA_APPROVERS    = 'qa-team'                   // Jenkins user IDs / groups allowed to approve UAT
    RM_APPROVERS    = 'release-managers'          // allowed to approve Pre-Prod
    // ------------------------------------
  }

  stages {

    stage('Checkout') {
      steps {
        checkout scm
        script {
          env.SHORT_SHA = sh(returnStdout: true, script: 'git rev-parse --short=8 HEAD').trim()
          env.IMAGE_TAG = "${env.BUILD_NUMBER}-${env.SHORT_SHA}"
          currentBuild.displayName = "#${env.BUILD_NUMBER} ${env.IMAGE_TAG}"
        }
      }
    }

    stage('Lint & Unit Test') {
      agent { docker { image 'python:3.12-slim'; reuseNode true; args '-e HOME=/tmp' } }
      steps {
        sh '''
          pip install --quiet --user -r requirements-dev.txt
          python -m flake8 .
          python -m pytest --junitxml=junit.xml --cov=app --cov-report=xml
        '''
      }
      post { always { junit allowEmptyResults: true, testResults: 'junit.xml' } }
    }

    stage('Static Analysis') {
      when { expression { params.RUN_SONAR } }
      steps {
        withSonarQubeEnv('sonarqube') {
          sh 'sonar-scanner -Dsonar.projectKey=demo-app -Dsonar.sources=app -Dsonar.python.coverage.reportPaths=coverage.xml'
        }
        timeout(time: 10, unit: 'MINUTES') { waitForQualityGate abortPipeline: true }
      }
    }

    stage('Build & Push Image (once)') {
      when { anyOf { branch 'develop'; branch 'release/*' } }   // feature/* branches stop after tests
      steps {
        withCredentials([usernamePassword(credentialsId: 'registry-creds', usernameVariable: 'REG_USER', passwordVariable: 'REG_PASS')]) {
          sh '''
            docker build --build-arg FAIL_HEALTH=${SIMULATE_BAD_RELEASE} --build-arg APP_VERSION=${IMAGE_TAG} -t ${IMAGE_NAME}:${IMAGE_TAG} .
            echo "$REG_PASS" | docker login -u "$REG_USER" --password-stdin
            docker push ${IMAGE_NAME}:${IMAGE_TAG}
            docker logout
          '''
        }
      }
    }

    stage('Deploy SIT') {
      when { anyOf { branch 'develop'; branch 'release/*' } }
      steps { script { deployAndVerify('sit', env.SIT_URL) } }
    }

    stage('QA Approval') {
      when { branch 'release/*' }                              // UAT/Pre-Prod only from release branches
      steps {
        timeout(time: 1, unit: 'HOURS') {
          input message: "SIT passed for ${env.IMAGE_TAG}. Promote to UAT?",
                ok: 'Approve for UAT', submitter: env.QA_APPROVERS
        }
      }
    }

    stage('Deploy UAT') {
      when { branch 'release/*' }                              // UAT/Pre-Prod only from release branches
      steps { script { deployAndVerify('uat', env.UAT_URL) } }
    }

    stage('Release Manager Approval') {
      when { branch 'release/*' }                              // UAT/Pre-Prod only from release branches
      steps {
        timeout(time: 1, unit: 'HOURS') {
          input message: "UAT signed off for ${env.IMAGE_TAG}. Release to Pre-Prod?",
                ok: 'Approve for Pre-Prod', submitter: env.RM_APPROVERS
        }
      }
    }

    stage('Deploy Pre-Prod') {
      when { branch 'release/*' }                              // UAT/Pre-Prod only from release branches
      steps { script { deployAndVerify('preprod', env.PREPROD_URL) } }
    }
  }

  post {
    success { echo "Released ${env.IMAGE_TAG} through SIT -> UAT -> Pre-Prod" }
    failure { echo "Pipeline failed for ${env.IMAGE_TAG}. Any failed deploy was already reverted in Git." }
  }
}

// Promote the SAME image tag into <envName>, wait for it to go live, smoke test it.
// If anything fails, revert the promotion commit so ArgoCD restores the last stable tag.
def deployAndVerify(String envName, String url) {
  withCredentials([usernamePassword(credentialsId: 'github-creds', usernameVariable: 'GH_USER', passwordVariable: 'GH_TOKEN')]) {
    sh 'rm -rf gitops && git clone --quiet https://${GH_USER}:${GH_TOKEN}@${GITOPS_REPO} gitops'
    def promoteSha = ''
    dir('gitops') {
      promoteSha = sh(returnStdout: true, script: "./scripts/promote.sh ${envName} ${env.IMAGE_TAG} | tail -1").trim()
    }
    try {
      // The smoke test first waits until ArgoCD has rolled out the new version, then checks health + API.
      sh "RETRIES=36 SLEEP=5 ./scripts/smoke_test.sh ${url} ${env.IMAGE_TAG}"
    } catch (err) {
      echo "Verification FAILED in ${envName}. Reverting ${promoteSha} in GitOps repo."
      dir('gitops') { sh "./scripts/rollback.sh ${promoteSha}" }
      error "Deploy to ${envName} failed and was rolled back: ${err}"
    }
  }
}
