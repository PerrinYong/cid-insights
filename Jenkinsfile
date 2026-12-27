// Trusted main-only Pipeline from SCM. Keep PR jobs outside the production folder.
pipeline {
    agent none
    options {
        skipDefaultCheckout()
        disableConcurrentBuilds()
        disableRestartFromStage()
        buildDiscarder(logRotator(numToKeepStr: '20', artifactNumToKeepStr: '5'))
        timeout(time: 120, unit: 'MINUTES')
    }
    parameters {
        booleanParam(name: 'DEPLOY_CN', defaultValue: false,
                     description: 'Request approval to deploy this exact build to cidinsight.cn')
    }
    environment {
        CI = 'true'
        UV_LOCKED = '1'
    }
    stages {
        stage('Build candidate') {
            agent { label 'cid-build' }
            stages {
                stage('Checkout and install') {
                    steps {
                        checkout scm
                        script {
                            env.CID_REVISION = sh(returnStdout: true, script: 'git rev-parse HEAD').trim()
                            env.CID_RELEASE = "jenkins-${env.BUILD_NUMBER}-${env.CID_REVISION.take(12)}-cn"
                            env.CID_ARCHIVE = ".local/releases/${env.CID_RELEASE}.tar.gz"
                            currentBuild.description = env.CID_RELEASE
                        }
                        sh '''
                            set -eu
                            test -z "$(git status --porcelain --untracked-files=all)"
                            test ! -e .local/build.cn.env
                            test ! -e apps/web/public/data/current.json
                            docker version --format '{{.Server.Version}}'
                            uv sync --extra dev --locked
                            npm --prefix apps/web ci
                        '''
                    }
                }
                stage('Verify product') {
                    steps {
                        sh 'uv run --locked python scripts/cicd/verify-ci.py'
                    }
                }
                stage('Build API and Web') {
                    steps {
                        sh '''
                            set -eu
                            test -z "$(git status --porcelain --untracked-files=all)"
                            uv run --locked python scripts/cicd/build.py --release-id "$CID_RELEASE"
                            uv run --locked python scripts/cicd/check.py --release-id "$CID_RELEASE"
                            test "$(git rev-parse HEAD)" = "$CID_REVISION"
                            test -z "$(git status --porcelain --untracked-files=all)"
                        '''
                        script {
                            env.CID_SHA256 = sh(returnStdout: true, script: 'sha256sum "$CID_ARCHIVE"').trim().tokenize()[0]
                        }
                        archiveArtifacts artifacts: env.CID_ARCHIVE, fingerprint: true, followSymlinks: false
                    }
                }
            }
        }
        stage('Approve CN deployment') {
            when { expression { params.DEPLOY_CN } }
            steps {
                timeout(time: 30, unit: 'MINUTES') {
                    input message: "Deploy ${env.CID_RELEASE} to cidinsight.cn? Commit ${env.CID_REVISION}, SHA-256 ${env.CID_SHA256}",
                          ok: 'Deploy', submitter: 'cid-release-managers'
                }
            }
        }
        stage('Deploy and verify CN') {
            when { beforeAgent true; expression { params.DEPLOY_CN } }
            agent { label 'cid-deploy-cn' }
            steps {
                checkout scm
                sh '''
                    set -eu
                    test "${BRANCH_NAME:-main}" = main
                    test -z "${CHANGE_ID:-}"
                    test "$(git rev-parse HEAD)" = "$CID_REVISION"
                    test "$(git rev-parse refs/remotes/origin/main)" = "$CID_REVISION"
                    test -z "$(git status --porcelain --untracked-files=all)"
                    test ! -e .local/build.cn.env
                    test ! -e "$CID_ARCHIVE"
                    mkdir -p .local/releases
                    uv sync --extra dev --locked
                    npm --prefix apps/web ci
                    (cd apps/web && ./node_modules/.bin/playwright install chromium)
                '''
                unarchive mapping: [(env.CID_ARCHIVE): env.CID_ARCHIVE]
                sh '''
                    set -eu
                    echo "$CID_SHA256  $CID_ARCHIVE" | sha256sum --check -
                    uv run --locked python scripts/cicd/check.py --release-id "$CID_RELEASE"
                '''
                withCredentials([
                    file(credentialsId: 'cid-cn-production-env', variable: 'CID_PRODUCTION_FILE'),
                    file(credentialsId: 'cid-cn-ssh-key', variable: 'CID_SSH_FILE'),
                    file(credentialsId: 'cid-cn-known-hosts', variable: 'CID_HOSTS_FILE'),
                    file(credentialsId: 'cid-cn-tls-chain', variable: 'CID_CERT_FILE'),
                    file(credentialsId: 'cid-cn-tls-key', variable: 'CID_KEY_FILE'),
                    file(credentialsId: 'cid-cn-rds-ca', variable: 'CID_CA_FILE')
                ]) {
                    sh 'uv run --locked python scripts/cicd/deploy.py --jenkins --release-id "$CID_RELEASE"'
                }
            }
        }
    }
}
