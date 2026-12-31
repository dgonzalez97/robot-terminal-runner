*** Settings ***
Documentation     Schedule an echo in a private tmux session and verify its output.
Library           Process
Library           OperatingSystem

*** Variables ***
${TMUX_SESSION_NAME}    robot-test
${COMMAND}              echo "Hello from tmux!"
${EXPECTED_OUTPUT}      Hello from tmux!
${WAIT_TIME}            5
${LOG_FILE}             ${OUTPUT DIR}${/}tmux_output.log

*** Test Cases ***
Schedule Command Execution in Tmux
    [Documentation]    Wait, send a command, and verify a complete line of output.
    ${socket}=    Evaluate    'robot-runner-' + uuid.uuid4().hex    modules=uuid
    Run Tmux    ${socket}    new-session    -d    -s    ${TMUX_SESSION_NAME}    /bin/sh
    TRY
        Sleep    ${WAIT_TIME}
        Run Tmux    ${socket}    send-keys    -t    ${TMUX_SESSION_NAME}    --    ${COMMAND}    Enter
        Wait Until Keyword Succeeds    2s    100ms    Check Pane Output    ${socket}
    FINALLY
        Run Tmux    ${socket}    kill-session    -t    ${TMUX_SESSION_NAME}
    END

*** Keywords ***
Run Tmux
    [Arguments]    ${socket}    @{args}
    ${result}=    Run Process    tmux    -L    ${socket}    -f    /dev/null    @{args}
    Should Be Equal As Integers    ${result.rc}    0    msg=${result.stderr}
    RETURN    ${result.stdout}

Check Pane Output
    [Arguments]    ${socket}
    ${pane}=    Run Tmux    ${socket}    capture-pane    -t    ${TMUX_SESSION_NAME}    -p
    Create File    ${LOG_FILE}    ${pane}
    Should Contain    ${pane.splitlines()}    ${EXPECTED_OUTPUT}
