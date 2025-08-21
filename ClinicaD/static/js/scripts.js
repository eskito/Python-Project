document.addEventListener('DOMContentLoaded', () => {
    const medicoSelect = document.getElementById('medico');
    const dataInput = document.getElementById('data');
    const horaSelect = document.getElementById('hora');

    function updateHorarios() {
        const medicoId = medicoSelect.value;
        const data = dataInput.value;

        if (medicoId && data) {
            // Mostrar indicador de carregamento
            horaSelect.innerHTML = '<option value="" disabled selected>A carregar horários...</option>';
            
            fetch(`/get_available_slots?medico_id=${medicoId}&data=${data}`)
                .then(response => response.json())
                .then(slots => {
                    horaSelect.innerHTML = '';
                    if (slots.length === 0) {
                        horaSelect.innerHTML = '<option value="" disabled>Nenhum horário disponível</option>';
                    } else {
                        slots.forEach(slot => {
                            const option = document.createElement('option');
                            option.value = slot;
                            option.text = slot;
                            horaSelect.appendChild(option);
                        });
                    }
                })
                .catch(error => {
                    console.error('Erro ao carregar horários:', error);
                    horaSelect.innerHTML = '<option value="" disabled>Erro ao carregar horários</option>';
                });
        } else {
            horaSelect.innerHTML = '<option value="" disabled>Selecione médico e data</option>';
        }
    }

    medicoSelect.addEventListener('change', updateHorarios);
    dataInput.addEventListener('change', updateHorarios);
    
    // Atualizar horários se já houver seleções ao carregar
    if (medicoSelect.value && dataInput.value) {
        updateHorarios();
    }
});