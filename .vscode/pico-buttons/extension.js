// Status bar buttons that press keys in the "Pico wireless console" task's terminal.
const vscode = require("vscode");

const TASK = "Pico wireless console";
const BUTTONS = [
    { id: "pico.upload", text: "$(cloud-upload) Upload to Pico", key: "\x1b[18~", // F7
      tip: "Save and copy the changed files to the Pico. The program is left stopped." },
    { id: "pico.stop", text: "$(debug-stop) Ctrl+C", key: "\x03",
      tip: "Stop the program on the Pico" },
    { id: "pico.run", text: "$(play) Ctrl+D", key: "\x04",
      tip: "Run code.py on the Pico. The robot may drive!" },
];

function findConsole() {
    const running = vscode.tasks.taskExecutions.some((e) => e.task.name === TASK);
    return running ? vscode.window.terminals.find((t) => t.name.includes(TASK)) : undefined;
}

async function press(button) {
    const terminal = findConsole();
    if (!terminal) {
        const task = (await vscode.tasks.fetchTasks()).find((t) => t.name === TASK);
        if (!task) {
            vscode.window.showErrorMessage(`Can't find the task "${TASK}" in this folder.`);
            return;
        }
        vscode.window.showInformationMessage(
            "Opening the Pico console. Type the password, then press the button again.");
        await vscode.tasks.executeTask(task);
        return;
    }
    if (button.id === "pico.upload" && !(await vscode.workspace.saveAll(false))) {
        vscode.window.showErrorMessage("Some files couldn't be saved, so nothing was uploaded.");
        return;
    }
    terminal.show();
    terminal.sendText(button.key, false);
}

function activate(context) {
    BUTTONS.forEach((button, i) => {
        const item = vscode.window.createStatusBarItem(
            button.id, vscode.StatusBarAlignment.Left, 100 - i);
        item.name = `Pico: ${button.text.replace(/\$\(.*?\) /, "")}`;
        item.text = button.text;
        item.tooltip = button.tip;
        item.command = button.id;
        item.show();
        context.subscriptions.push(
            item, vscode.commands.registerCommand(button.id, () => press(button)));
    });
}

module.exports = { activate };
