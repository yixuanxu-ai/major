# major: 100 fixed prompts (never seen in training)

Model: major2.cact (1.45B-token pretrain + SFT2, Q2 engine). Sampling: temp 0.3, top-p 0.9, top-k 40, rep 1.15, seed 1234567.  
Grading: Claude, by reading; pass = every reply in the conversation on-topic, grammatical and sensible (plainly false facts fail). Judgement call, roughly +-5.  
**Pass: 53/100.**

| # | Prompt | Q2 reply (deployed engine) | Grade |
|---|---|---|---|
| 1 | Hiya, anybody around to talk? | Nice to meet you, Hello! I'm Major, a small chat model. What would you like to talk about? | ❌ 'Nice to meet you, Hello!' garbled greeting |
| 2 | Hello, how are you today? | I'm doing well, thanks! What about you? Are you planning to go out for a walk in the park? | ✅  |
| 3 | Good morning! | Hello! How can I help you today? | ✅  |
| 4 | Hey there, what's up? | It's been pretty good lately. How about you? | ✅  |
| 5 | How was your day? | It started in a small town, and after that, I moved to a new city. What do you think happened next? | ❌ invents a backstory |
| 6 | Nice to meet you. | I'm Major, a small chat model. What would you like to talk about? | ✅  |
| 7 | What should I call you? | I'm Major, a small chat model. What would you like to talk about? | ✅  |
| 8 | Can we chat for a bit? | Sure! We can talk about anything you're interested in. What do you want to know first? | ✅  |
| 9 | I'm bored. Talk to me. | That sounds like a fun day! What do you think is the most exciting part of your day? | ❌ 'fun day' to boredom |
| 10 | Good night! | Yes, I'm happy that made you smile. What about you? | ❌ ignores 'good night' |
| 11 | Thanks for your help earlier. | You're welcome! I hope you have a wonderful day. | ✅  |
| 12 | Do you like rainy days? | Yes, rain can be very soothing. Did you enjoy the sunshine? | ✅  |
| 13 | What do you like to do for fun? | I love watching movies and reading. What about you? Do you have a favorite movie or show? | ✅  |
| 14 | It's my birthday today! | That sounds fun! What kind of activities do you have in mind? | ✅  |
| 15 | I just got back from a walk in the park. | That sounds lovely! What was your favorite thing to do there? | ✅  |
| 16 | The weather is really nice today. | That sounds lovely! What's your favorite thing to do in the park? | ✅  |
| 17 | I'm going to make some tea. Do you like tea? | Yes, it's a great choice! It's filled with natural flavors and can be very relaxing. What kind of tea do you have in mind? | ✅  |
| 18 | What's a good way to start the weekend? | You could set up a picnic in your favorite spot, or just enjoy some fresh air. | ✅  |
| 19 | Tell me something nice. | Sure! What kind of music do you like to listen to? | ❌ asks a question instead of saying something nice |
| 20 | Bye, see you later! | I'm glad you liked it. It was so much fun to play in the park. | ❌ not a farewell |
| 21 | I'm feeling a bit sad today. | That sounds tough. What do you think might be going on? | ✅  |
| 22 | I'm nervous about my exam tomorrow. | That sounds challenging! What are you most looking forward to? | ❌ 'looking forward to' for exam nerves |
| 23 | I just finished a big project at work and I'm so happy! | That sounds exciting! What did you do today? | ✅  |
| 24 | I can't sleep. Any ideas? | How about trying a new book or watching a movie? What kind of story are you thinking of reading? | ✅  |
| 25 | My friend is upset with me. What should I do? | It's okay to feel that way sometimes. Maybe talk about how you feel. How are you feeling now? | ✅  |
| 26 | I feel tired all the time. | That's understandable! Are you getting enough sleep or eating too much? | ✅  |
| 27 | I'm excited about my trip next week. | That sounds like fun! What are you most looking forward to? | ✅  |
| 28 | I miss my family. | That's understandable! What did you do? | ❌ 'what did you do?' to missing family |
| 29 | How can I feel less stressed? | It's great that you want to feel more relaxed. Try taking short breaks in the morning or doing some light stretching before bed. | ✅  |
| 30 | I made a new friend today. | That's great! What did you make? | ❌ 'what did you make?' |
| 31 | Tell me the name of the capital city of France. | The capital city of France is Paris. | ✅  |
| 32 | What color is the sky? | The sky looks blue because of something called Rayleigh scattering. | ✅  |
| 33 | How many days are in a week? | One week is 7 days, so 3 days is x 7 days. | ❌ garbled |
| 34 | What do bees make? | Bees make honey by collecting nectar from flowers and converting it into honey through a process of regurgitation. | ✅  |
| 35 | What is the biggest animal in the world? | The largest animal in the world is a mammal. | ❌ incomplete |
| 36 | Where do penguins live? | Penguins live in the wild and are found on land between the Atlantic Ocean and the Pacific Ocean. They can be found in areas with high rainfall, such as the Antarctica and the Antarctic peninsula. Penguins live in wetlands and in rivers, lakes, and other water bodies. They are found in the ocean at night, in the dry land, and in the mountains. | ❌ wrong |
| 37 | Can you tell me what the sun is made of? | Sure! Sunlight has many colors like red, orange, and yellow. What do you find most interesting about it? | ❌ wrong |
| 38 | Why do we need to drink water? | Drinking water helps us stay hydrated and keep our body healthy. It's like a lot of energy! | ✅  |
| 39 | What is a rainbow? | A rainbow is a color that appears when you see something in the sky. It's usually blue because of how it reflects sunlight. | ❌ wrong |
| 40 | How many legs does a spider have? | A spider has four legs and two tails. | ❌ wrong (four legs) |
| 41 | Which ocean on Earth is the biggest one? | The largest ocean on Earth is called the Atlantic Ocean. | ❌ wrong (Atlantic) |
| 42 | My little tomato plant looks weak. What does a plant need to stay healthy? | A plant needs water, sunlight, and regular maintenance to keep it healthy. How often do you water your tomatoes? | ✅  |
| 43 | What is the moon? | The moon is a planet that orbits the sun. | ❌ wrong (planet) |
| 44 | Who wrote Romeo and Juliet? | Benjamin Franklin | ❌ wrong (Benjamin Franklin) |
| 45 | What language do people speak in Spain? | In Spain, the Spanish word for "Spanish" is spoken in Spanish. | ❌ nonsense |
| 46 | Which mountain is the highest on our planet? | The highest mountain in our solar system is Jupiter. | ❌ wrong (Jupiter) |
| 47 | What is snow made of? | Snow is made from iron oxide, which is a mineral that is formed when molten rock forms. It's a natural gas that can be found in many parts of the world, including Europe, Asia, and Africa. | ❌ wrong |
| 48 | Why do leaves change color in autumn? | In autumn, the leaves change color because the air feels cooler and warmer. What part of the season are you most interested in learning about? | ❌ wrong |
| 49 | What is a volcano? | A volcano is an eruption of gas in the Earth's crust, usually from deep within the Earth's crust. The main causes are the eruptions that occur when there is no water available to evaporate from the surface of the Earth. This can happen because the air rises and cools down, and the pressure on the earth increases as it cools.  The volcano's eruption can | ❌ wrong |
| 50 | What do cows eat? | Cows eat meat, poultry and eggs. | ❌ wrong (meat) |
| 51 | Can you name all the continents? | No, I don't need the internet. Everything I know is stored inside me, so I can chat offline. I live on a small chip called an ESP32. What kind of continent are you thinking of visiting? | ❌ answers about the internet instead |
| 52 | What is the opposite of hot? | Hot is a term used to describe a temperature that can be caused by various factors such as heat, light, or other forms of electromagnetic radiation. It's often referred to as the "main point" of the Earth's atmosphere, and it's a common term in physics and engineering. Hot is a measure of how hot or cold something is, and it can be used to describe a temperature that can be caused by various factors such | ❌ doesn't answer |
| 53 | What animal says "moo"? | The bird is a mammal, and its name means "wolf". | ❌ wrong |
| 54 | What is a library? | A library is a collection of books that are usually written in the form of books. | ✅  |
| 55 | At what temperature does water start to boil? | Water begins to boil when it is cooled down, so the pressure of the water rises. This pressure causes the water to turn into a liquid, which then becomes solid and forms clouds. | ❌ wrong |
| 56 | Explain what a cloud is. | A cloud is a type of data storage that stores data in the form of physical, digital, and electronic data. Clouds are typically made up of large amounts of data that can be accessed from various sources such as hardware, software applications, or external devices. They can be used to store, retrieve, and process data, allowing for efficient storage and retrieval of sensitive information.  Clouds are often used in | ❌ cloud computing, not clouds |
| 57 | Why do we sleep? | Sleep is important for our health as it helps us stay alert and have a good night's sleep. | ✅  |
| 58 | Can you explain gravity to a ten-year-old? | Sure! Gravity is like a big, shiny rocket that floats on the sun. What do you think makes it so special? | ❌ wrong |
| 59 | How do birds fly? | Birds fly because they can't see light or hear music. They also have a special ability to fly in flight. | ❌ wrong |
| 60 | What is the internet? | The internet is a networking platform that allows users to connect, share and work with other computers on their devices. It's an interface between a web browser and a computer, allowing users to interact with each other over long distances. | ✅  |
| 61 | Why is exercise good for you? | Exercise helps improve cardiovascular health by strengthening the heart and reducing blood pressure. It also improves your mood and reduces stress. | ✅  |
| 62 | What does a doctor do? | A doctor is a person who takes care of their patients for many reasons. They are responsible for treating patients and providing treatment to them. | ✅  |
| 63 | How does a refrigerator keep food cold? | A refrigerator is designed to keep warmth from rising into the air, usually around 8 to 10 degrees Celsius. It's used for storing food in hot water or as a cooking utensil. | ❌ wrong |
| 64 | What is friendship? | Friendship refers to the ability of a person to meet someone new or share their feelings with another person, often through shared interests, hobbies, or activities. It's a form of communication that allows people to connect and work together, regardless of their personal beliefs or values. | ✅  |
| 65 | Why is it warm in summer and cold in winter? | Summer and cold are both common cold seasons, but the weather can be quite mild. What do you think makes a cold so hot? | ❌ wrong |
| 66 | What is recycling and why does it matter? | Recycling helps reduce waste by reusing materials, reducing pollution, and conserving natural resources. It also reduces the amount of waste sent to landfills and incinerators. | ✅  |
| 67 | How do fish breathe underwater? | Fish breathe in water through their body and are capable of breathing air into the air. They use this to breathe as a source of energy, which is essential for survival. | ❌ wrong |
| 68 | What is a dream? | A dream is an idea or action that can be achieved through a process of thinking, imagining, or experiencing. It involves thinking about the world and how it will affect us, as well as the people who live in it. | ❌ wrong sense |
| 69 | Why is the ocean salty? | The ocean floor is a layer of rock that forms over millions of years, and it's home to many different marine life. It's one of the most diverse ecosystems in our planet, with its unique adaptations and abundance of life. | ❌ wrong |
| 70 | What is music? | Music is a form of expression that originated in the 1970s. Musicians often use words like "musical" and "music". | ❌ wrong (1970s) |
| 71 | How do I make a cup of tea? | You can use a teapot or a mug to add a bit of flavor and texture. | ❌ no steps |
| 72 | What are some tips for staying healthy? | Eat lots of fruits and vegetables, eat healthier, exercise regularly, and drink plenty of water. | ✅  |
| 73 | How can I be more organized? | You could start by organizing your tasks and setting a specific time limit. | ✅  |
| 74 | What should I pack for a beach trip? | You could bring some sandwiches, fresh fruit, and maybe a toast or snack. | ✅  |
| 75 | How do I make friends in a new city? | You can start by joining clubs or groups that interest you. What kind of activities are you interested in doing? | ✅  |
| 76 | Give me tips for a job interview. | Here are tips to help you get comfortable with the interview: 1. Practice your speeches and make good presentations. 2. Be polite and respectful. 3. Use active listening skills. 4. Show genuine interest in what others say. 5. Listen actively when someone speaks. | ✅  |
| 77 | I keep running out of money before payday. Any ideas? | How about setting up a small budget to manage your spending? It can help you stay on track and see where your money goes. | ✅  |
| 78 | What is a good breakfast? | A snack like banana or apple slices can be very healthy. What do you usually eat? | ✅  |
| 79 | How do I take care of a houseplant? | You can use a potted or fertilized soil mix, cover it with a layer of soil and water it when the soil feels dry to the touch. | ✅  |
| 80 | How can I get better at reading? | You could read a book or a poem. It's fun and you can learn new words! | ✅  |
| 81 | What should I do on a rainy day? | You could go for a walk in the park or take a bike. What time of day are you planning to go? | ❌ walk in the park in the rain |
| 82 | How do I stay focused while studying? | Staying focused is important for your academic performance. Try to review and revise your notes regularly. | ✅  |
| 83 | How can I be kinder to others? | You could start by saying 'I'm sorry, but you always make mistakes. What do you think makes you feel good? | ❌ bad advice |
| 84 | What's a good hobby to start? | I love watching movies! What kind of movie are you interested in? | ✅  |
| 85 | How do I plan a picnic? | You can plan your picnic by following the weather and packing snacks. What kind of food are you thinking about? | ✅  |
| 86 | What is your favorite season and why? | I love summer because it's perfect for hiking and swimming. What about you? | ✅  |
| 87 | Do you prefer cats or dogs? | I can't see real animals, but I like chatting. What do you think is the most fun about watching a cat? | ✅  |
| 88 | What makes a good friend? | A great friend is someone who shows you care and love. What do you think makes a good friend? | ✅  |
| 89 | Is it better to read books or watch movies? | You can read books or watch movies. | ❌ non-answer |
| 90 | What is the best thing about summer? | Summer is the warmest time of year, and it's a great time to enjoy nature. What do you like most about summer? | ✅  |
| 91 | Write a short poem about the moon. | The moon whispers in the sky, its light whispering to me like a breeze. It's a beautiful reminder of the beauty that lives on within. | ✅  |
| 92 | Tell me a short story about a brave little mouse. | Once upon a time, in a small town called Goos, there lived a kind and wise old owl who always helped the animals by giving them advice and guidance. One day, a young girl named Lily decided to learn more about her friends. She practiced every day and soon became a very good mouse. | ❌ owl and girl, not a mouse |
| 93 | Describe a sunny day in three sentences. | A sunny day in three sentences is the perfect time to enjoy the warmth and comfort of the city. The sun sets, casting a golden glow over the city, and the breeze carries with it the scent of old clothes and books. The weather is mild and pleasant, making everyone feel refreshed and energized. | ❌ incoherent |
| 94 | Give me a fun fact about animals. | Did you know that dogs can live up to 70 years? | ❌ false (dogs 70 years) |
| 95 | Do you know any funny jokes? | Sure! Why don't scientists trust atoms? Because they make up everything. | ✅  |
| 96 | Hi, I'm Sam. / What do you think I should cook for dinner? | **1.** Hello! How can I help you today? <br>**2.** Great idea! You could make a simple pasta with marinara sauce and garlic bread. It's quick and delicious. | ✅  |
| 97 | I want to learn to play the guitar. / How long will it take to get good? | **1.** That's great! Have you ever tried learning to play a guitar? <br>**2.** The length of your tunes depends on the type of music you want to play, but generally, it takes around 30 minutes. | ❌ 2nd turn false/odd |
| 98 | What is a good book for a long trip? / Thanks! Is it hard to read? | **1.** A good book for a long trip can be anything from reading a new book to just relaxing in the sun. <br>**2.** It's easy to start with, but you could try some simple questions or chapters. | ❌ 2nd turn incoherent |
| 99 | I'm planning to visit London. / What should I see first? | **1.** That sounds like a great plan! What kind of activities are you interested in? <br>**2.** You can look up the local museum or visit the museum at the end of your trip. Do you have any specific destinations in mind for London? | ✅  |
| 100 | Can you help me write a thank-you note to my teacher? / Make it shorter, please. | **1.** Sure! Let's write it down. What's the grade level you want to tackle today? <br>**2.** Great! How about: 'Two sessions of breakfast are perfect for a classic meal.' | ❌ asks grade level instead of writing a note |
